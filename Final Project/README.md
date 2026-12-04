# Final Project — The Listening Flower

**Team:** Tzu-Yi (Monica) Wei, Alison Liu

**Help.** We used Claude (AI) to help write and debug the code in [`code/`](code/) (the Pi
programs, the voice / emotion brain and the TouchDesigner build scripts). The concept, the
mechanical flower, the design decisions and the testing are our own.

---

## Concept

**Big idea.** A mechanical flower that listens to how your day went and answers with light,
movement, music and projection. You walk up, the flower wakes and opens, and asks
*"How was your day?"*. You talk to it (in English); your words appear on the wall as you speak.
When you stop for five seconds, the flower closes for a moment to "feel your words", then
**blooms in the emotion it heard** — happy, sad, angry or bored — with its petals swaying,
its lights breathing, music playing and projected light flowing over the petals and the wall.
It says goodbye with *"I'll keep today's feelings for you. See you tomorrow."*

**Motivation.** Many people end the day without telling anyone how it actually felt. Saying it
out loud to something that visibly *responds* is a small ritual of being heard — without
being judged, advised or recorded.

**Target users.** Students and anyone at the end of a day, in a public or shared space
(a lounge, a studio, an exhibition). No app, no login, no screen to touch: you only walk up
and talk.

**User experience (one visit, ~1.5 min).**

| Stage | What the visitor experiences | What the system does |
| :--- | :--- | :--- |
| idle | A closed flower glowing softly; a calm shimmer on the petals | waits for someone within ~1 m (Pi camera) |
| greet | The flower opens and lights up: *"Hello. How was your day? Tell me how you feel."* | servo opens, light on, greeting on the wall |
| listen | Their words appear on the wall as they speak | microphone → Whisper speech-to-text |
| process | The flower closes and pulses: *"Let me feel your words..."* | 5 s of silence → local LLM picks the emotion |
| bloom | The flower blooms in their emotion: petals sway, light breathes, music, colour, particles; their silhouette and hands glow on the wall and stir the light | emotion → petal speed, light, song, colours, projection |
| farewell | *"I'll keep today's feelings for you. See you tomorrow."* The flower folds and dims | petals close, light fades |

Privacy by design: speech recognition and the emotion model run **offline on the laptop**;
the camera images never leave the Pi (only hand positions, a tiny silhouette mask and
"someone is close" are sent), and nothing is recorded or saved.

## Timeline

| Date | Milestone |
| :--- | :--- |
| Nov 9 | Concept submitted |
| Nov 11 | Teams formed |
| Nov 16 / 18 | Working sessions — flower mechanism, servo calibration |
| Nov 18 | Servo flower opens / closes reliably; proximity sensor (VCNL4040) triggers it |
| Nov 25 | Lights (bulb + stamen) on the servo HAT, brightness follows the petals |
| Nov 26 | TouchDesigner controls the flower over OSC; voice → emotion → bloom flow working end to end |
| Nov 28 | Moved to a Raspberry Pi 5; power-up order fixed (undervoltage when the lights were full) |
| Nov 29 | Whole demo runs from one script; bloom changed to a lotus-like sway |
| Nov 30 | New audio-reactive visuals (lines + particles); Pi USB camera replaces the proximity sensor for "someone is here" + hand interaction |
| Dec 1 | Silhouette afterimage, body motion moves the particles, two-hand zoom / pinch-to-hook the lines |
| Dec 3 | Projection mapping onto the real flower (Kantan Mapper), particles leave the flower's edge |
| Week of Dec 1 | Functional check-off |
| Dec 7 | Final presentation |
| Dec 14 | Write-up & documentation due |

## Parts Needed

| Part | Used for |
| :--- | :--- |
| Raspberry Pi 5 + 27 W USB-C supply | runs the flower (servo, lights) and the camera |
| SparkFun Servo pHAT (PCA9685) + its own USB-C supply | drives the servo and the light MOSFETs |
| Miuzei MS24 20 kg digital servo, **270° version** | opens / closes all 6 petals through one center rod |
| 3D-printed / laser-cut flower: 6 petals, center rod, slider ring, links | the mechanism |
| 2 MOSFET modules + bulb + stamen LEDs | the flower's light (pHAT ch1 = bulb, ch2 = stamen) |
| USB webcam (on the Pi) | someone within ~1 m, hands, silhouette |
| SparkFun VCNL4040 proximity sensor (Qwiic) | the first presence sensor (still supported) |
| MacBook (Apple silicon) + microphone | speech-to-text, emotion model, TouchDesigner |
| Projector | lights the flower and the wall behind it |
| Speaker | the bloom music |

## Fall-back Plan

Every part can be replaced by a simpler one without changing the experience:

- **Presence:** Pi camera → VCNL4040 proximity sensor → press Enter on the laptop.
- **Speech:** microphone + Whisper → type the sentence (`flower_brain.py --text`).
- **Hands:** Pi camera → the Mac's own camera (`EYE=mac ./start_demo.sh`).
- **Flower:** if the servo or Pi fails, the projection, music and words still run (`flower_brain.py --no-pi`).
- **Projection mapping:** if alignment is off on the day, switch to the plain screen output (the emotion display without mapping).

## Exploration of Ideas

<!-- TODO: initial sketches / notes (no AI assistance) — scans or photos go in sketches/ -->

## Design Process & Idea Development

<!-- TODO: photos / videos of the flower versions, the mechanism, early screen tests -->

What changed along the way (from our build notes):

- **Bloom motion.** First the petals followed the music's loudness — it twitched. We changed it to a
  lotus-like sway: all the way open and closed on a smooth wave, speed set by the emotion
  (happy 7 s, angry 6.5 s, sad 12 s, bored 14 s per cycle), music only nudges the speed ±25 %.
- **Presence sensing.** The VCNL4040 only triggers within ~10 cm, so visitors had to touch the flower.
  We moved to the Pi's USB camera: a face ≥ 11 % of the picture width (~1 m) or a body silhouette
  filling ≥ 25 % of the picture counts as "someone is here".
- **Visuals.** A ball of glowing dots → a friend's audio-reactive wire ball + particle style (kick-driven),
  refined finer → then, once the projector lit the real flower, the flower itself became the visual:
  projection mapping with water-like light on the petals and particles leaving its edge.
- **Words on screen.** The physical flower blocked the bottom of the projection, so all text moved to the
  upper half.
- **Mapping tool.** Parametric alignment (sliders) and a per-petal handle editor were too hard to use
  by eye; TouchDesigner's built-in Kantan Mapper (draw a shape over the flower, like MadMapper) worked.

## Technical Development

The system has two halves that talk over OSC (UDP) on the same Wi-Fi:

```mermaid
flowchart LR
    subgraph Pi["Raspberry Pi 5 (physical flower)"]
        osc[flower_osc.py<br/>servo + lights]
        cam[pi_camera.py<br/>USB camera, MediaPipe]
    end
    subgraph Mac["MacBook"]
        brain[flower_brain.py<br/>mic, Whisper, Ollama,<br/>state machine]
        td[TouchDesigner<br/>visuals, words, music,<br/>projection mapping]
    end
    cam -- "/seen (someone ~1 m)" --> brain
    cam -- "/hands, silhouette mask" --> td
    brain -- "/open /light" --> osc
    brain -- "/state /prompt /transcript /emotion /petals" --> td
    td -- "music levels" --> brain
    td --> projector[(Projector)]
```

| Port | From → to | Messages |
| :--- | :--- | :--- |
| 7000 | brain → Pi `flower_osc.py` | `/open 0-1`, `/light 0-1` |
| 7001 | brain / Pi camera → TouchDesigner | `/state /prompt /transcript /emotion /voice /level /petals`, `/hands` |
| 7003 | Pi camera → TouchDesigner | silhouette mask (UDP, 96×72 bytes) |
| 7100 | Pi camera / TouchDesigner → brain | `/seen`, `/presence`, music levels |

### Part 1 — The physical flower (Raspberry Pi)

**Mechanism.** One servo turns a drive link that pushes a center rod up and down; a slider ring on the
rod moves the six petal arms. The servo only needs about −40° … +30° around its middle.

**Servo + calibration** — [`servo_flower.py`](code/servo_flower.py)
- MS24 270° servo on Servo pHAT channel 0 (0.5–2.5 ms pulse). Angles are offsets from the middle (135°).
- Calibrated by hand with `jog`: **closed = −40°, open = +30°** (`flower_calib.json`).
- The last position is saved to `flower_state.json` every second, so the servo never jumps on start-up
  (a 20 kg servo jumping 70° can break the links). `start_demo.sh` asks where the petals are before
  anything moves.

**Lights** — [`light_test.py`](code/light_test.py), [`flower_light.py`](code/flower_light.py)
- Two MOSFET modules on pHAT channels 1 (bulb) and 2 (stamen), PWM at the servo's 50 Hz.
- Brightness follows how far open the petals are, with gamma 2.2 and a 50 % cap (full on was too bright).

**OSC server on the Pi** — [`flower_osc.py`](code/flower_osc.py)
- Listens on 7000 (and 9000) for `/open`, `/light`, `/bulb`, `/stamen`.
- Moves the servo at most 40°/s (full open/close ≈ 1.75 s), smooths the light, saves the position.
- Also reads the VCNL4040 and sends `/presence` back (when the sensor is attached).

**Camera eye** — [`pi_camera.py`](code/pi_camera.py) (MediaPipe Tasks on the Pi 5, ~13 fps)
- Face detector → "someone within ~1 m" (`/seen`), with a body-silhouette fallback for turned-away faces.
- Hand landmarker → palm positions, speeds and pinch (thumb–index) → `/hands` to TouchDesigner.
- Selfie segmenter → a small silhouette mask → TouchDesigner. No image is ever stored or sent.

**Power lessons.** Plug the Pi's own 27 W supply first, wait for it to boot, *then* the pHAT supply —
the other way round the Pi only negotiates 3 A and browns out when the lights go full.
Always `sudo shutdown -h now` before unplugging (an unclean power cut emptied the state file).

### Part 2 — The brain and TouchDesigner (Mac)

**Brain** — [`flower_brain.py`](code/flower_brain.py)
- State machine: idle → greet → listen → process → bloom → farewell → cooldown.
- Speech: `faster-whisper` small.en on the Apple GPU, voice-activity filter; 5 s of silence ends listening.
- Emotion: local **Ollama `qwen2.5:1.5b`** returns one of happy / sad / angry / bored + intensity.
- Drives the petals and light (lotus sway per emotion, angry adds a flicker) and tells TouchDesigner
  the state, words, emotion and where the petals are going.

**TouchDesigner** (2025, Non-Commercial, 1280×720) — built entirely by scripts, run in the Textport:

| Script | Builds |
| :--- | :--- |
| [`td_setup_music.py`](code/td_setup_music.py) | `/project1/music`: the song per emotion, loudness levels |
| [`td_setup_emotion.py`](code/td_setup_emotion.py) | `/project1/emotion`: OSC in, words (fade in / hold / fade out), audio-reactive wire ball + particles (kick from the audioAnalysis palette), hands, silhouette afterimage, body-motion forces, two-hand zoom, pinch-to-hook |
| [`td_setup_mapping.py`](code/td_setup_mapping.py) | `/project1/mapping`: the projection — water-light texture on the flower, particles leaving the flower's edge, wall layer, Kantan Mapper + Stoner |
| [`td_dev_bridge.py`](code/td_dev_bridge.py) | development helper: run snippets / save frames from outside TD (local only) |

**Projection mapping** — [`td_setup_mapping.py`](code/td_setup_mapping.py)
- The flower's picture (720×720): caustic "water light" in the emotion colour, slow rings pushed by the
  music's kick, brighter as the petals open (follows `/petals` at the servo's speed).
- **Kantan Mapper** (TouchDesigner's built-in mapper): draw a shape over the real flower on the projector,
  fill it with that picture, drag its points to fit — like MadMapper.
- Particles are emitted from **the edge of the drawn shape** (read back from the mapped picture every frame)
  and drift out onto the wall; the wall keeps the words, the silhouette and the hand lights.
- Alignment and look are saved to `mapping_calib.json`; the Kantan shape / Stoner warps to `mapping_*.tox`.

### How to run

1. Pi: 27 W supply → wait 30 s → pHAT supply. Mac on the same Wi-Fi.
2. TouchDesigner: open the project; if needed run `td_setup_music.py`, `td_setup_emotion.py`,
   `td_setup_mapping.py` in the Textport; open `/project1/emotion/window` on the projector.
3. `cd "Final Project/code" && ./start_demo.sh` → answer where the petals are (`c` / `o`).
   It starts Ollama, the Pi flower, the Pi camera and the brain. Ctrl+C stops everything and closes the flower.
   `./start_demo.sh calibrate` runs only the petals (for lining up the projection).
4. Before unplugging the Pi: `ssh pi@alison.local 'sudo shutdown -h now'`.

Mac setup: `python3.12 -m venv mac-venv`, then `faster-whisper sounddevice python-osc mediapipe numpy`;
`brew install ollama && ollama pull qwen2.5:1.5b`. Pi: `~/flower/.venv` with
[`requirements.txt`](code/requirements.txt) + `mediapipe opencv-python-headless`; models in [`models/`](models/).

## Functional Check-off

The core loop — **someone comes close → the flower greets → they speak → the right emotion blooms
(petals, light, music, visuals)** — runs end to end from one script.

<!-- TODO: date of the check-off and feedback from the teaching team -->

## User Testing

<!-- TODO: test plan, participants, what we observed, video link -->

## Iteration

<!-- TODO: what changed after testing, and why -->

## Final Design

<!-- TODO: photos and video of the final installation -->

## Reflection

<!-- TODO: what we learned / wish we knew at the start -->

## Group Work Distribution

| Member | Contributions |
| :--- | :--- |
| Tzu-Yi (Monica) Wei | |
