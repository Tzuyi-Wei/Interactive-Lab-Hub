"""Mechanical flower v3: one servo opens and closes all 6 petals.

The servo turns the drive link, which pushes the center rod up and down;
the slider ring on the rod moves the 6 petal arms through the links.
The servo only needs about +-30 degrees around its middle position.

Hardware: Miuzei MS24 20kg digital servo, 270 degree version
(0.5-2.5 ms pulse = 0-270 deg, middle 1.5 ms = 135 deg), on channel 0 of the
SparkFun Servo pHAT. Power the pHAT from its own USB-C cable (not from the Pi).

Angles in this file are offsets from the servo's middle position:
0 = middle, negative/positive = the two directions. Which direction opens
the flower depends on how the horn was mounted, so calibrate first.

Run (source ~/venv/bin/activate first):
    python servo_flower.py center   # go to middle -> then attach the horn (README step 5)
    python servo_flower.py jog      # nudge by hand, save the closed / open positions
    python servo_flower.py open     # open once
    python servo_flower.py close    # close once
    python servo_flower.py loop     # open / close forever (Ctrl+C closes and stops)
    python servo_flower.py 12       # go to offset +12 degrees
"""
import json
import sys
import time
from pathlib import Path

import pi_servo_hat

SERVO_CH = 0
SERVO_RANGE = 270     # MS24 270 degree version
MIN_MS, MAX_MS = 0.5, 2.5
MIDDLE = 135          # real servo degrees at the middle (1.5 ms)
LIMIT = 40            # never go further than this from the middle, protects the linkage

CALIB_FILE = Path(__file__).with_name("flower_calib.json")
STATE_FILE = Path(__file__).with_name("flower_state.json")   # last position, so startup doesn't jump
DEFAULTS = {"closed": -30, "open": 30}   # starting guess, README says about +-30

MOVE_SECONDS = 2.5    # full open or close; slower looks more like a real flower
STEP_DELAY = 0.02

servo = pi_servo_hat.PiServoHat(min_pt=MIN_MS, max_pt=MAX_MS)
servo.restart()


def load_state():
    try:
        return float(json.loads(STATE_FILE.read_text())["angle"])
    except (FileNotFoundError, KeyError, ValueError):
        return None


def save_state():
    if current is not None:
        STATE_FILE.write_text(json.dumps({"angle": round(current, 1)}))


current = load_state()   # None = unknown, the first move will jump


def load_calib():
    if CALIB_FILE.exists():
        return {**DEFAULTS, **json.loads(CALIB_FILE.read_text())}
    return dict(DEFAULTS)


def save_calib(calib):
    CALIB_FILE.write_text(json.dumps(calib, indent=2))
    print(f"saved {calib} -> {CALIB_FILE.name}")


def clamp(offset):
    return max(-LIMIT, min(LIMIT, offset))


def write(offset):
    global current
    offset = clamp(offset)
    real_deg = MIDDLE + offset
    # the library only knows swing=180, so scale real degrees onto 0-180
    servo.move_servo_position(SERVO_CH, real_deg * 180 / SERVO_RANGE, swing=180)
    current = offset


def ease_in_out(t):
    return t * t * (3 - 2 * t)


def move_to(target, seconds=MOVE_SECONDS):
    target = clamp(target)
    if current is None:
        write(target)
        time.sleep(0.5)
        save_state()
        return
    start = current
    steps = max(1, int(seconds / STEP_DELAY))
    for i in range(1, steps + 1):
        write(start + (target - start) * ease_in_out(i / steps))
        time.sleep(STEP_DELAY)
    save_state()


def jog():
    calib = load_calib()
    offset = 0
    move_to(offset, seconds=1.5)
    print("Nudge the servo to find the flower's positions.")
    print("  number (e.g. 5 or -3) = move by that many degrees")
    print("  c = save as CLOSED   o = save as OPEN   q = quit")
    while True:
        try:
            cmd = input(f"[now {offset:+.0f}] > ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            print("\nstopped, servo stays where it is")
            break
        if cmd == "q":
            break
        elif cmd == "c":
            calib["closed"] = offset
            save_calib(calib)
        elif cmd == "o":
            calib["open"] = offset
            save_calib(calib)
        else:
            try:
                offset = clamp(offset + float(cmd))
            except ValueError:
                print("?")
                continue
            move_to(offset, seconds=0.3)


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else "loop"
    calib = load_calib()

    if arg == "center":
        move_to(0, seconds=1.5)
        print("at middle - attach the horn roughly horizontal now")
    elif arg == "jog":
        jog()
    elif arg == "open":
        move_to(calib["open"])
    elif arg == "close":
        move_to(calib["closed"])
    elif arg == "loop":
        write(calib["closed"])
        time.sleep(1)
        while True:
            print("opening")
            move_to(calib["open"])
            time.sleep(2)
            print("closing")
            move_to(calib["closed"])
            time.sleep(2)
    else:
        move_to(float(arg), seconds=1.0)
        print(f"at offset {current:+.0f}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        if CALIB_FILE.exists():
            print("\nstopped, closing petals")
            move_to(load_calib()["closed"], seconds=1.0)
        else:
            print("\nstopped (not calibrated yet, servo stays where it is)")
