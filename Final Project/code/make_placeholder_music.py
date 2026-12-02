"""Make four placeholder music loops, one per emotion, until the real music is chosen.

Writes Final Project/music/placeholder_<emotion>.wav (30 s, loops cleanly).
Run on the Mac:  ../mac-venv/bin/python make_placeholder_music.py
To use real music later: put happy.wav / sad.wav / angry.wav / bored.wav (or .mp3)
in the same music folder; td_setup_emotion.py picks those over the placeholders.
"""
import wave
from pathlib import Path

import numpy as np

RATE = 44100
SECONDS = 30
OUT = Path(__file__).resolve().parent.parent / "music"
t_all = np.arange(RATE * SECONDS) / RATE


def note(freq, length, attack=0.01, decay=0.3, shape="sine"):
    t = np.arange(int(RATE * length)) / RATE
    if shape == "sine":
        wave_ = np.sin(2 * np.pi * freq * t)
    elif shape == "tri":
        wave_ = 2 / np.pi * np.arcsin(np.sin(2 * np.pi * freq * t))
    else:  # saw
        wave_ = 2 * ((freq * t) % 1) - 1
    env = np.minimum(1, t / attack) * np.exp(-t / decay)
    return wave_ * env


def kick(length=0.4):
    t = np.arange(int(RATE * length)) / RATE
    freq = 50 + 100 * np.exp(-t * 30)                   # pitch drops: the "thump"
    return np.sin(2 * np.pi * np.cumsum(freq) / RATE) * np.exp(-t * 8)


def snare(length=0.2):
    t = np.arange(int(RATE * length)) / RATE
    return np.random.default_rng(1).uniform(-1, 1, t.size) * np.exp(-t * 25)


def place(track, sound, at, gain=1.0):
    i = int(at * RATE) % track.size
    end = min(track.size, i + sound.size)
    track[i:end] += gain * sound[: end - i]
    if i + sound.size > track.size:                     # wrap around so the loop is seamless
        track[: i + sound.size - track.size] += gain * sound[end - i:]


def hz(midi):
    return 440 * 2 ** ((midi - 69) / 12)


def happy():
    track, beat = np.zeros_like(t_all), 60 / 120
    chords = [[60, 64, 67], [65, 69, 72], [67, 71, 74], [60, 64, 67]]   # C F G C
    for b in range(int(SECONDS / beat)):
        chord = chords[(b // 8) % 4]
        place(track, kick(), b * beat, 0.9)
        for k in range(2):                                 # eighth-note arpeggio
            m = chord[(b * 2 + k) % 3] + 12
            place(track, note(hz(m), 0.4, decay=0.15, shape="tri"), b * beat + k * beat / 2, 0.25)
        if b % 4 == 0:
            place(track, note(hz(chord[0] - 24), beat * 4, attack=0.02, decay=1.0), b * beat, 0.5)
    return track


def sad():
    track, beat = np.zeros_like(t_all), 60 / 60
    chords = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]   # Am F C G
    for b in range(int(SECONDS / beat)):
        chord = chords[(b // 4) % 4]
        if b % 4 == 0:
            for m in chord:                                # slow swelling pad
                place(track, note(hz(m), beat * 4, attack=1.2, decay=3.0), b * beat, 0.18)
            place(track, note(hz(chord[0] - 12), beat * 4, attack=0.5, decay=3.0), b * beat, 0.35)
        place(track, note(hz(chord[b % 3] + 12), 2.0, decay=0.8), b * beat + 0.5, 0.12)
        place(track, kick(0.6), b * beat, 0.25)            # soft heartbeat
    return track


def angry():
    track, beat = np.zeros_like(t_all), 60 / 150
    roots = [40, 40, 43, 38]                               # low E E G D
    for b in range(int(SECONDS / beat)):
        root = roots[(b // 8) % 4]
        place(track, kick(0.3), b * beat, 1.0)
        if b % 2 == 1:
            place(track, snare(), b * beat, 0.5)
        for k in range(2):                                 # chugging power chord
            chug = note(hz(root), beat / 2, decay=0.12, shape="saw") + note(hz(root + 7), beat / 2, decay=0.12, shape="saw")
            place(track, np.tanh(3 * chug), b * beat + k * beat / 2, 0.35)
    return track


def bored():
    track, beat = np.zeros_like(t_all), 60 / 70
    for b in range(int(SECONDS / beat)):
        place(track, note(hz(50), beat * 0.9, attack=0.05, decay=0.6), b * beat, 0.3)   # same low note
        if b % 4 == 3:
            place(track, note(hz(57), beat, attack=0.1, decay=0.5), b * beat, 0.12)
    track += 0.08 * np.sin(2 * np.pi * hz(38) * t_all)    # flat drone
    return track


def save(name, track):
    track = track / max(1e-9, np.abs(track).max()) * 0.8
    left = track
    right = np.roll(track, int(0.012 * RATE))              # tiny delay = a little width
    data = (np.stack([left, right], axis=1) * 32767).astype("<i2")
    path = OUT / f"placeholder_{name}.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())
    print("wrote", path)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, make in (("happy", happy), ("sad", sad), ("angry", angry), ("bored", bored)):
        save(name, make())
