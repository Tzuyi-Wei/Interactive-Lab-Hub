"""Mechanical flower: open when someone comes close (VCNL4040 proximity sensor).
The lights (ch1 bulb, ch2 stamen) follow the petals: closed = dark, open = bright
(see flower_light.py).

Uses the servo setup and calibration (flower_calib.json) from servo_flower.py,
so run `python servo_flower.py jog` once after attaching the linkage.

Sensor: SparkFun Qwiic Proximity VCNL4040 (I2C 0x60). begin() already sets it to
max sensitivity (200 mA IR LED, longest integration, 16-bit). Higher = closer.
At startup it measures the empty background for a moment and puts the
thresholds just above it, so keep hands away for the first second.

Run (from this folder):
    ../.venv/bin/python flower_main.py          # A: hand comes close -> open, leaves -> close
    ../.venv/bin/python flower_main.py follow   # B: the closer the hand, the wider it opens
    ../.venv/bin/python flower_main.py raw      # just print sensor values, to tune the numbers
"""
import sys
import time

import qwiic_proximity

import flower_light as fl
import light_test as light
import servo_flower as flower

# thresholds are "how far above the empty background"
NEAR_ABOVE = 4       # open when reading > background + this
FAR_ABOVE = 2        # hand gone when reading < background + this (hysteresis)
FOLLOW_FULL_ABOVE = 100   # follow mode: fully open at background + this
HOLD_SECONDS = 3.0   # stay open this long after the hand leaves
SMOOTH = 0.3         # 0-1, higher = reacts faster, lower = less jitter
TICK = 0.05

FOLLOW_SPEED = 30    # degrees per second the servo may move in follow mode

sensor = qwiic_proximity.QwiicProximity()
if not sensor.connected:
    sys.exit("VCNL4040 not found on I2C 0x60 - check the Qwiic cable")
sensor.begin()

level = 0.0
NEAR = FAR = FOLLOW_FULL = 0.0


def calibrate_background(seconds=1.0):
    """Measure the empty background, then set the thresholds above it."""
    global level, NEAR, FAR, FOLLOW_FULL
    time.sleep(0.2)
    samples = []
    end = time.time() + seconds
    while time.time() < end:
        samples.append(sensor.get_proximity())
        time.sleep(0.02)
    background = max(samples)
    level = sum(samples) / len(samples)
    NEAR = background + NEAR_ABOVE
    FAR = background + FAR_ABOVE
    FOLLOW_FULL = background + FOLLOW_FULL_ABOVE
    print(f"background {background}  -> open > {NEAR:.0f}, close < {FAR:.0f}")


def read():
    """Smoothed proximity reading."""
    global level
    level += SMOOTH * (sensor.get_proximity() - level)
    return level


def run_trigger(calib):
    is_open = False
    last_near = 0.0
    fl.move_with_light(calib["closed"], calib, seconds=1.0)
    print("ready - bring your hand close to the sensor")
    while True:
        p = read()
        now = time.time()
        if p > NEAR:
            last_near = now
            if not is_open:
                print(f"hand detected ({p:.0f}) -> opening")
                fl.move_with_light(calib["open"], calib)
                is_open = True
        elif is_open and p < FAR and now - last_near > HOLD_SECONDS:
            print("hand gone -> closing")
            fl.move_with_light(calib["closed"], calib)
            is_open = False
        time.sleep(TICK)


def run_follow(calib):
    angle = calib["closed"]
    fl.move_with_light(angle, calib, seconds=1.0)
    max_step = FOLLOW_SPEED * TICK
    print("follow mode - move your hand closer / further")
    while True:
        p = read()
        t = min(1.0, max(0.0, (p - FAR) / (FOLLOW_FULL - FAR)))
        target = calib["closed"] + (calib["open"] - calib["closed"]) * t
        angle += max(-max_step, min(max_step, target - angle))
        flower.write(angle)
        fl.set_lights(fl.openness(angle, calib))
        time.sleep(TICK)


def run_raw():
    while True:
        print(f"raw {sensor.get_proximity():5d}   smoothed {read():7.1f}", end="\r")
        time.sleep(TICK)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "trigger"
    calib = flower.load_calib()
    light.wake_chip()
    calibrate_background()
    if mode == "raw":
        run_raw()
    elif mode == "follow":
        run_follow(calib)
    else:
        run_trigger(calib)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nstopped, closing petals")
        calib = flower.load_calib()
        fl.move_with_light(calib["closed"], calib, seconds=1.0)
        light.all_off()
