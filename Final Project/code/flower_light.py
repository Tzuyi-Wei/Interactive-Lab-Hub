"""Flower + light: the light follows the petals.

Closed = dark, fully open = PEAK brightness. The brightness is computed from
how far open the petals are, so the light always matches the flower, also
halfway through a move.

Uses servo_flower.py (servo on ch0, flower_calib.json, flower_state.json)
and light_test.py (lights on ch1 bulb, ch2 stamen).

Run (from this folder):
    ../.venv/bin/python flower_light.py once   # open + light up, hold, close + dim
    ../.venv/bin/python flower_light.py loop   # keep doing that (Ctrl+C closes and stops)
"""
import sys
import time

import servo_flower as flower
import light_test as light

PEAK = 0.5            # brightness when fully open (full on felt too bright)
GAMMA = 2.2           # so the light looks like it brightens evenly
CHANNELS = (light.BULB_CH, light.STAMEN_CH)
HOLD_OPEN = 3.0       # seconds to stay open in once / loop
HOLD_CLOSED = 2.0


def openness(angle, calib):
    """0 = closed, 1 = fully open."""
    span = calib["open"] - calib["closed"]
    return max(0.0, min(1.0, (angle - calib["closed"]) / span))


def set_lights(level):
    for ch in CHANNELS:
        light.set_light(ch, PEAK * level ** GAMMA)


def move_with_light(target, calib, seconds=flower.MOVE_SECONDS):
    start = flower.current
    if start is None:
        sys.exit("servo position unknown - run `servo_flower.py close` first")
    target = flower.clamp(target)
    steps = max(1, int(seconds / flower.STEP_DELAY))
    for i in range(1, steps + 1):
        angle = start + (target - start) * flower.ease_in_out(i / steps)
        flower.write(angle)
        set_lights(openness(angle, calib))
        time.sleep(flower.STEP_DELAY)
    flower.save_state()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "once"
    calib = flower.load_calib()
    light.wake_chip()
    if flower.current is None:
        sys.exit("servo position unknown - run `servo_flower.py close` first")
    set_lights(openness(flower.current, calib))   # start matching where the petals are

    while True:
        print("opening + light up")
        move_with_light(calib["open"], calib)
        time.sleep(HOLD_OPEN)
        print("closing + dim")
        move_with_light(calib["closed"], calib)
        if mode != "loop":
            break
        time.sleep(HOLD_CLOSED)
    light.all_off()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nstopped, closing petals")
        move_with_light(flower.load_calib()["closed"], flower.load_calib(), seconds=1.5)
        light.all_off()
