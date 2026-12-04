"""Flower brain - runs on the Mac and drives the whole visitor experience.

    idle      flower closed, light breathing softly, screen dark
    greet     someone comes close -> flower opens, light up, screen invites them to talk
    listen    the flower listens; their words appear on the screen as they speak
    process   5 s of silence -> flower closes, screen says it is feeling the words
    bloom     flower reopens; music, particles, petals and light follow the emotion
    farewell  flower folds today's feelings away, light fades, "see you tomorrow"
    cooldown  wait for the visitor to leave, then back to idle

Speech -> text: faster-whisper (small.en, offline). Text -> emotion: Ollama
(qwen2.5:1.5b, offline), always one of happy / sad / angry / bored + intensity 0-1.

OSC
    out -> Pi (flower_osc.py, port 7000):   /open 0-1, /light 0-1
    out -> TouchDesigner (port 7001):       /state, /prompt, /transcript, /emotion, /level, /voice,
                                             /petals 0-1 (where the petals are going)
    in  <- port 7100:                        /presence 0|1 (Pi sensor), /seen 0|1 (Pi camera, pi_camera.py),
                                             /bulb /open (music levels from TouchDesigner)

Run (from this folder, with the Mac venv):
    ../mac-venv/bin/python flower_brain.py            # microphone + Pi sensor
    ../mac-venv/bin/python flower_brain.py --text     # type sentences instead of speaking
    ../mac-venv/bin/python flower_brain.py --no-pi    # do not send anything to the Pi
Press Enter while idle to pretend someone came close (no sensor needed).
"""
import argparse
import json
import math
import queue
import random
import socket
import sys
import threading
import time
import urllib.request

import numpy as np
from pythonosc.dispatcher import Dispatcher
from pythonosc.osc_server import ThreadingOSCUDPServer
from pythonosc.udp_client import SimpleUDPClient

EMOTIONS = ("happy", "sad", "angry", "bored")

BRAIN_PORT = 7100
TD_PORT = 7001
PI_PORT = 7000

WHISPER_MODEL = "small.en"
# vad_filter skips silence (otherwise whisper invents text for it and gets very slow)
WHISPER_OPTIONS = dict(language="en", beam_size=1, temperature=0.0, vad_filter=True,
                       condition_on_previous_text=False, without_timestamps=True)
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
OLLAMA_MODEL = "qwen2.5:1.5b"

# timing (seconds)
GREET_SECONDS = 6.5        # petals open (~2 s) and the greeting line fades in, stays, fades out (TD)
SILENCE_END = 5.0          # this long without speaking = they are done
NO_SPEECH_TIMEOUT = 25.0   # nobody spoke at all -> give up
MAX_LISTEN = 60.0
PROCESS_MIN = 5.0          # keep the "feeling your words" moment at least this long
BLOOM_SECONDS = 40.0
FAREWELL_SECONDS = 8.0
COOLDOWN_MAX = 15.0        # back to idle after this, even if the sensor still sees someone

PROMPTS = {
    "idle": "",
    "greet": "Hello. How was your day?\nTell me how you feel. I'm listening.",
    "listen": "I'm listening...",
    "process": "Let me feel your words...",
    "bloom": "",
    "farewell": "I'll keep today's feelings for you.\nSee you tomorrow.",
    "cooldown": "",
}

# bloom: the petals sway like a lotus - all the way open and all the way closed, again and
# again, on a smooth wave that slows at both ends. The emotion sets how fast; the music only
# nudges the speed (louder = a little faster), never the position, so the petals never twitch.
#   period = seconds for one full open-and-close
#   light = (base, swing): the light breathes with the petals, brightest when fully open
BLOOM = {
    "happy": dict(period=7.0,  light=(0.45, 0.55)),
    "sad":   dict(period=12.0, light=(0.3, 0.4)),
    "angry": dict(period=6.5,  light=(0.4, 0.35)),   # plus a random flicker
    "bored": dict(period=14.0, light=(0.3, 0.2)),
}
MUSIC_NUDGE = 0.25   # louder music sways up to 25 % faster, quieter up to 25 % slower
# light levels are "how bright it looks"; the Pi turns them into PWM with gamma 2.2 (and a
# 50 % cap), so 0.3 is a faint glow and 1.0 is the brightest it gets

SAMPLE_RATE = 16000
BLOCK = 1600               # 0.1 s of audio per block
PARTIAL_EVERY = 1.5        # update the on-screen transcript this often
TICK = 0.05


# ---------------------------------------------------------------- speech ---
class Ears:
    """Microphone + voice activity + faster-whisper."""

    def __init__(self, use_mic):
        self.use_mic = use_mic
        self.blocks = queue.Queue()
        self.audio = []            # blocks recorded during listen
        self.level = 0.0           # 0-1 voice level, for the light
        self.noise = 0.003         # running estimate of the room's background
        self.recording = False
        self.model = None
        self.busy = threading.Lock()
        if use_mic:
            import sounddevice as sd
            self.stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, blocksize=BLOCK,
                                         dtype="float32", callback=self._on_audio)
            self.stream.start()

    def load_model(self):
        from faster_whisper import WhisperModel
        print(f"loading whisper {WHISPER_MODEL} ...", flush=True)
        try:   # Apple GPU, about 2x faster on the M4
            self.model = WhisperModel(WHISPER_MODEL, device="mps", compute_type="float16")
            self.model.transcribe(np.zeros(SAMPLE_RATE, np.float32), **WHISPER_OPTIONS)
            device = "mps"
        except Exception:
            self.model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
            device = "cpu"
        print(f"whisper ready ({device})", flush=True)

    def _on_audio(self, data, frames, t, status):
        self.blocks.put(data[:, 0].copy())

    def start(self):
        self.audio = []
        self.recording = True
        while not self.blocks.empty():
            self.blocks.get_nowait()

    def stop(self):
        self.recording = False

    def poll(self):
        """Read new audio. Returns True if this tick contained speech."""
        spoke = False
        while not self.blocks.empty():
            block = self.blocks.get_nowait()
            rms = float(np.sqrt(np.mean(block ** 2)))
            threshold = max(0.008, self.noise * 3)
            loud = rms > threshold
            if not loud:
                self.noise += 0.05 * (rms - self.noise)
            spoke = spoke or loud
            self.level = min(1.0, max(0.0, (rms - threshold) / (threshold * 6)))
            if self.recording:
                self.audio.append(block)
        return spoke

    def transcribe(self):
        if not self.audio or self.model is None:
            return ""
        with self.busy:
            audio = np.concatenate(self.audio)[-SAMPLE_RATE * 30:]   # last 30 s is plenty
            segments, _ = self.model.transcribe(audio, **WHISPER_OPTIONS)
            return " ".join(s.text.strip() for s in segments).strip()


# --------------------------------------------------------------- emotion ---
SYSTEM_PROMPT = (
    "You read what a visitor told a flower about their day and decide how they feel. "
    "Answer with exactly one emotion from: happy, sad, angry, bored. "
    "intensity is 0 to 1 (0.3 mild, 0.6 clear, 0.9 very strong). "
    "If they say almost nothing or sound flat or tired of things, choose bored."
)
SCHEMA = {
    "type": "object",
    "properties": {"emotion": {"type": "string", "enum": list(EMOTIONS)},
                   "intensity": {"type": "number"}},
    "required": ["emotion", "intensity"],
}
KEYWORDS = {
    "happy": "happy glad great good love fun excited amazing awesome nice wonderful joy yay",
    "sad": "sad cry lonely miss lost tired hurt sorry depressed down upset failed fail",
    "angry": "angry mad hate annoyed furious unfair stupid annoying frustrated pissed",
    "bored": "bored boring nothing same whatever meh dull",
}


def guess_by_keywords(text):
    words = text.lower().split()
    scores = {e: sum(w.strip(".,!?") in KEYWORDS[e].split() for w in words) for e in EMOTIONS}
    best = max(scores, key=scores.get)
    return (best, 0.5) if scores[best] else ("bored", 0.3)


def classify(text):
    """-> (emotion, intensity, source)"""
    if not text.strip():
        return "bored", 0.3, "empty"
    body = json.dumps({
        "model": OLLAMA_MODEL, "stream": False, "format": SCHEMA, "keep_alive": "60m",
        "options": {"temperature": 0},
        "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                     {"role": "user", "content": text}],
    }).encode()
    try:
        req = urllib.request.Request(OLLAMA_URL, body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            answer = json.loads(json.loads(r.read())["message"]["content"])
        emotion = answer["emotion"] if answer.get("emotion") in EMOTIONS else "bored"
        intensity = max(0.0, min(1.0, float(answer.get("intensity", 0.5))))
        return emotion, intensity, "ollama"
    except Exception as e:
        print(f"  (ollama failed: {e} - using keywords)", flush=True)
        emotion, intensity = guess_by_keywords(text)
        return emotion, intensity, "keywords"


# ------------------------------------------------------------------ brain ---
def resolve(host):
    """alison.local -> IP once, so each OSC message doesn't wait on a name lookup."""
    try:
        ip = socket.gethostbyname(host)
        print(f"Pi: {host} -> {ip}")
        return ip
    except OSError:
        sys.exit(f"cannot find the Pi at {host} - is the Mac on the same Wi-Fi? (or use --pi IP / --no-pi)")


class Brain:
    def __init__(self, args):
        self.args = args
        self.td = SimpleUDPClient("127.0.0.1", TD_PORT)
        self.pi = None if args.no_pi else SimpleUDPClient(resolve(args.pi), PI_PORT)
        self.ears = Ears(use_mic=not args.text)
        self.state = None
        self.since = time.time()
        self.present = False         # from the Pi sensor
        self.seen, self.seen_t = False, 0.0   # from the Pi camera (a face within ~1 m)
        self.fake_present = False    # Enter key
        self.music = {"bulb": 0.0, "open": 0.0}
        self.music_lo, self.music_hi = 0.0, 1.0   # this song's quiet..loud range (bloom)
        self.sway, self.sway_t = 0.0, 0.0         # lotus sway phase (bloom)
        self.typed = None            # --text: the sentence typed during listen
        self.transcript = ""
        self.heard_speech = False
        self.last_voice = 0.0
        self.last_partial = 0.0
        self.result = None           # (emotion, intensity, source) from the classifier thread
        self.light = 0.0
        self.flicker = 0.0

    # --- outputs
    def send_td(self, addr, *values):
        try:
            self.td.send_message(addr, list(values) if len(values) != 1 else values[0])
        except OSError:
            pass

    def send_pi(self, open_, light):
        if self.pi:
            try:
                self.pi.send_message("/open", float(open_))
                self.pi.send_message("/light", float(light))
            except OSError:
                pass

    def set_transcript(self, text):
        if text != self.transcript:
            self.transcript = text
            self.send_td("/transcript", text)
            if text:
                print(f'  heard: "{text}"', flush=True)

    def go(self, state):
        self.state = state
        self.since = time.time()
        print(f"[{time.strftime('%H:%M:%S')}] -> {state}", flush=True)
        self.send_td("/state", state)
        self.send_td("/prompt", PROMPTS[state])
        if state == "idle":
            self.fake_present = False
            self.set_transcript("")
            self.send_td("/emotion", "none", 0.0)
        elif state == "listen":
            self.set_transcript("")
            self.typed = None
            self.heard_speech = False
            self.last_voice = time.time()
            self.last_partial = 0.0
            self.ears.start()
            if self.args.text:
                print("  type what you would say, then Enter:", flush=True)
        elif state == "process":
            self.ears.stop()
            self.result = None
            threading.Thread(target=self._process, daemon=True).start()
        elif state == "bloom":
            emotion, intensity, source = self.result
            print(f"  emotion: {emotion} {intensity:.2f} ({source})", flush=True)
            self.music_lo = self.music_hi = self.music["open"]   # learn this song's range from now
            self.sway, self.sway_t = 0.0, time.time()             # petals start closed (from process)
            self.send_td("/emotion", emotion, float(intensity))

    def _process(self):
        text = self.typed if self.args.text else self.ears.transcribe()
        if text is not None:
            self.set_transcript(text)
        self.result = classify(self.transcript)

    # --- inputs
    def on_osc(self, address, *args):
        key = address.strip("/").split("/")[-1].lower()
        if not args:
            return
        if key == "presence":
            self.present = bool(args[0])
        elif key == "seen":
            self.seen, self.seen_t = bool(args[0]), time.time()
        elif key in self.music:
            self.music[key] = float(args[0])

    def keyboard(self):
        for line in sys.stdin:
            line = line.strip()
            if self.state == "listen" and self.args.text:
                if line:
                    self.typed = line
                    self.set_transcript(line)
                    self.heard_speech = True
                    self.last_voice = time.time()
            elif self.state in ("idle", "cooldown") and line == "":
                self.fake_present = True
                print("  (pretending someone came close)", flush=True)

    def _partial(self):
        if not self.ears.busy.locked():
            self.set_transcript(self.ears.transcribe())

    def someone_close(self):
        """Sensor or camera (the camera repeats every second: older than 3 s = it stopped)."""
        return self.present or (self.seen and time.time() - self.seen_t < 3.0)

    # --- the flow
    def step(self):
        now = time.time()
        t = now - self.since
        someone = self.someone_close() or self.fake_present
        spoke = self.ears.poll()

        if self.state == "idle":
            open_, light = 0.0, 0.2 + 0.15 * (0.5 - 0.5 * math.cos(2 * math.pi * now / 5))   # soft breathing glow
            if someone:
                self.go("greet")

        elif self.state == "greet":
            open_, light = 1.0, min(0.85, t / 2 * 0.85)
            if t > GREET_SECONDS:
                self.go("listen")

        elif self.state == "listen":
            if spoke:
                self.heard_speech = True
                self.last_voice = now
            if (not self.args.text and self.heard_speech
                    and now - self.last_partial > PARTIAL_EVERY):
                self.last_partial = now
                threading.Thread(target=self._partial, daemon=True).start()
            open_ = 1.0
            light = 0.55 + 0.4 * self.ears.level       # the flower glows as they speak
            self.send_td("/voice", float(self.ears.level))   # the screen breathes with their voice
            quiet = now - self.last_voice
            if self.heard_speech and quiet > SILENCE_END:
                self.go("process")
            elif not self.heard_speech and t > NO_SPEECH_TIMEOUT:
                print("  nobody spoke", flush=True)
                self.go("farewell" if someone else "idle")
            elif t > MAX_LISTEN:
                self.go("process")

        elif self.state == "process":
            open_ = 0.0
            light = 0.25 + 0.25 * (0.5 - 0.5 * math.cos(2 * math.pi * t / 2.5))
            if t > PROCESS_MIN and self.result:
                self.go("bloom")

        elif self.state == "bloom":
            emotion, intensity, _ = self.result
            scale = 0.6 + 0.4 * intensity
            # this song's quiet..loud range, remembered over the last ~10 s (see go("bloom"))
            level = self.music["open"]
            self.music_lo = min(level, self.music_lo + 0.003)
            self.music_hi = max(level, self.music_hi - 0.003)
            swell = (level - self.music_lo) / max(0.05, self.music_hi - self.music_lo)
            b = BLOOM.get(emotion, BLOOM["bored"])
            speed = 2 * math.pi / b["period"] * (1 + MUSIC_NUDGE * (2 * swell - 1))
            self.sway += speed * min(0.2, now - self.sway_t)   # real time between steps
            self.sway_t = now
            open_ = 0.5 - 0.5 * math.cos(self.sway)     # 0 closed .. 1 open, slows at both ends
            light = (b["light"][0] + b["light"][1] * open_) * scale
            if emotion == "angry":
                if random.random() < 0.08:
                    self.flicker = random.uniform(0.7, 1.0)
                self.flicker *= 0.85
                light = max(light, self.flicker * scale)
            light = min(1.0, light)
            fade = min(1.0, t / 3)                          # ease in from the process glow
            light = fade * light + (1 - fade) * 0.3
            self.send_td("/level", float(light))
            if t > BLOOM_SECONDS:
                self.go("farewell")

        elif self.state == "farewell":
            open_ = 0.0
            light = 0.6 * max(0.0, 1 - t / (FAREWELL_SECONDS * 0.6))
            if t > FAREWELL_SECONDS:
                self.go("cooldown")

        else:  # cooldown
            open_, light = 0.0, 0.0
            if not self.someone_close() or t > COOLDOWN_MAX:
                self.go("idle")

        # smooth the light a little so state changes never jump
        self.light += 0.25 * (light - self.light)
        self.send_pi(open_, self.light)
        self.send_td("/petals", float(open_))   # the projection follows the petals (td_setup_mapping.py)

    def run(self):
        dispatcher = Dispatcher()
        dispatcher.set_default_handler(self.on_osc)
        server = ThreadingOSCUDPServer(("0.0.0.0", BRAIN_PORT), dispatcher)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        threading.Thread(target=self.keyboard, daemon=True).start()
        if not self.args.text:
            self.ears.load_model()
        print("warming up the emotion model ...", flush=True)
        print("  test:", classify("I had a really fun day with my friends"), flush=True)
        print(f"ready. OSC in :{BRAIN_PORT}, TouchDesigner :{TD_PORT}, "
              f"Pi {'off' if self.args.no_pi else self.args.pi + ':' + str(PI_PORT)}. "
              "Press Enter to pretend someone came close.", flush=True)
        self.go("idle")
        try:
            while True:
                self.step()
                time.sleep(TICK)
        finally:
            self.send_pi(0.0, 0.0)
            self.send_td("/state", "idle")
            server.shutdown()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--text", action="store_true", help="type sentences instead of using the mic")
    p.add_argument("--no-pi", action="store_true", help="do not send to the Pi")
    p.add_argument("--pi", default="alison.local", help="Pi host name or IP address")
    try:
        Brain(p.parse_args()).run()
    except KeyboardInterrupt:
        print("\nstopped", flush=True)


if __name__ == "__main__":
    main()
