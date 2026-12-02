"""Control the flower from TouchDesigner (or anything else) over OSC.

Listens on UDP ports 7000 and 9000 for these messages, each one float 0-1:
    /open     how far open the petals are (0 = closed, 1 = fully open)
    /bloom    same as /open (the TouchDesigner flower_ctrl setup sends this, on port 9000)
    /light    both lights (0 = off, 1 = PEAK brightness)
    /bulb     only the bulb light (ch1)
    /stamen   only the stamen light (ch2)
Only the last part of the address counts, so /flower/open works too.
Until a light message arrives, the lights follow the petals like flower_light.py.

The servo never jumps: it moves toward the target at most SERVO_SPEED degrees
per second, so sending 0 -> 1 in one step is safe for the linkage.

Presence: if the VCNL4040 proximity sensor is connected, this also tells the
computer that is sending us commands when someone comes close:
    /presence 1 or 0  ->  that computer, port 7100 (flower_brain.py on the Mac)
It is sent on every change and once a second.

Run (from this folder):
    ../.venv/bin/python flower_osc.py          # petals + lights
    ../.venv/bin/python flower_osc.py lights   # lights only: the servo gets no signal, /open is ignored
Ctrl+C closes the flower and turns the lights off.
"""
import sys
import threading
import time

from pythonosc.dispatcher import Dispatcher
from pythonosc.osc_server import ThreadingOSCUDPServer
from pythonosc.udp_client import SimpleUDPClient

import flower_light as fl
import light_test as light
import servo_flower as flower

PORTS = (7000, 9000)   # 7000: td_setup_*.py, 9000: TouchDesigner flower_ctrl
SERVO_SPEED = 40      # max degrees per second (full open/close = 70 deg -> ~1.8 s)
LIGHT_SMOOTH = 0.3    # 0-1 per tick, higher = lights react faster
TICK = 0.02
SAVE_EVERY = 1.0      # seconds between writes of flower_state.json

BRAIN_PORT = 7100     # flower_brain.py listens here for /presence
NEAR_ABOVE = 4        # sensor: someone is close when reading > background + this
FAR_ABOVE = 2         # ... and gone when reading < background + this
GONE_AFTER = 2.0      # seconds below FAR before reporting "gone"

lock = threading.Lock()
target = {"open": 0.0, "bulb": None, "stamen": None}   # None = follow the petals
last_msg = {"t": 0.0}
sender = {"ip": None}   # whoever sends us OSC gets the presence messages


def clamp01(x):
    return max(0.0, min(1.0, float(x)))


def on_message(client, address, *args):
    sender["ip"] = client[0]
    if not args:
        return
    key = address.rstrip("/").split("/")[-1].lower()
    try:
        value = clamp01(args[0])
    except (TypeError, ValueError):
        return
    with lock:
        if key in ("open", "bloom"):
            target["open"] = value
        elif key == "light":
            target["bulb"] = target["stamen"] = value
        elif key in ("bulb", "stamen"):
            target[key] = value
        else:
            return
        last_msg["t"] = time.time()


def watch_presence():
    """Read the proximity sensor and send /presence to whoever controls us."""
    try:
        import qwiic_proximity
        sensor = qwiic_proximity.QwiicProximity()
        if not sensor.connected:
            print("no proximity sensor (VCNL4040) - presence off")
            return
        sensor.begin()
    except Exception as e:
        print(f"proximity sensor failed ({e}) - presence off")
        return
    time.sleep(0.2)
    samples = []
    for _ in range(50):          # 1 s of empty background: keep hands away at startup
        samples.append(sensor.get_proximity())
        time.sleep(0.02)
    background = max(samples)
    level = sum(samples) / len(samples)
    print(f"presence sensor: background {background}, near > {background + NEAR_ABOVE}")
    present, last_near, last_sent = False, 0.0, 0.0
    while True:
        level += 0.3 * (sensor.get_proximity() - level)
        now = time.time()
        changed = False
        if level > background + NEAR_ABOVE:
            last_near = now
            if not present:
                present, changed = True, True
        elif present and level < background + FAR_ABOVE and now - last_near > GONE_AFTER:
            present, changed = False, True
        if changed:
            print(f"\npresence {'someone close' if present else 'gone'} ({level:.0f})")
        if sender["ip"] and (changed or now - last_sent > 1.0):
            try:
                SimpleUDPClient(sender["ip"], BRAIN_PORT).send_message("/presence", int(present))
            except OSError:
                pass
            last_sent = now
        time.sleep(0.05)


def main(lights_only=False):
    calib = flower.load_calib()
    if flower.current is None:
        raise SystemExit("servo position unknown - run `servo_flower.py close` first")
    light.wake_chip()
    target["open"] = fl.openness(flower.current, calib)

    dispatcher = Dispatcher()
    dispatcher.set_default_handler(on_message, needs_reply_address=True)
    servers = [ThreadingOSCUDPServer(("0.0.0.0", port), dispatcher) for port in PORTS]
    for server in servers:
        threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"listening for OSC on ports {PORTS}: /open (/bloom) /light /bulb /stamen (0-1). Ctrl+C to stop.")
    if lights_only:
        print("LIGHTS ONLY: the servo is not touched, /open is ignored")
    threading.Thread(target=watch_presence, daemon=True).start()

    angle = flower.current
    shown = {"bulb": 0.0, "stamen": 0.0}
    max_step = SERVO_SPEED * TICK
    last_save = last_print = 0.0
    try:
        while True:
            with lock:
                want_open = target["open"]
                want_light = {"bulb": target["bulb"], "stamen": target["stamen"]}

            goal = calib["closed"] + (calib["open"] - calib["closed"]) * want_open
            if not lights_only:
                angle += max(-max_step, min(max_step, goal - angle))
                flower.write(angle)

            petals = fl.openness(angle, calib)
            for name, ch in (("bulb", light.BULB_CH), ("stamen", light.STAMEN_CH)):
                want = petals if want_light[name] is None else want_light[name]
                shown[name] += LIGHT_SMOOTH * (want - shown[name])
                light.set_light(ch, fl.PEAK * shown[name] ** fl.GAMMA)

            now = time.time()
            if not lights_only and now - last_save > SAVE_EVERY:
                flower.save_state()
                last_save = now
            if now - last_print > 0.5 and now - last_msg["t"] < 1.0:
                print(f"open {want_open:.2f} (servo {angle:+.0f})  "
                      f"bulb {shown['bulb']:.2f}  stamen {shown['stamen']:.2f}   ", end="\r")
                last_print = now
            time.sleep(TICK)
    finally:
        for server in servers:
            server.shutdown()
        if not lights_only:
            flower.save_state()


if __name__ == "__main__":
    lights_only = len(sys.argv) > 1 and sys.argv[1] == "lights"
    try:
        main(lights_only)
    except KeyboardInterrupt:
        if lights_only:
            print("\nstopped, lights off")
        else:
            print("\nstopped, closing petals")
            calib = flower.load_calib()
            fl.move_with_light(calib["closed"], calib, seconds=1.5)
        light.all_off()
