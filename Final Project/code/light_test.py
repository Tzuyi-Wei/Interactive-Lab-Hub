"""Light test: two LED strings through MOSFET modules on the Servo pHAT.

    ch1 -> module 1 -> bulb light
    ch2 -> module 2 -> stamen light
    (ch0 is the servo, this script never touches it)

Talks to the pHAT's PCA9685 chip (I2C 0x40) directly, so it can set a real
0-100 % duty cycle and a true "fully on". The PWM frequency is shared by all
16 channels and must stay 50 Hz for the servo, so this script never changes it.

Run (from this folder):
    ../.venv/bin/python light_test.py on      # both fully on + timer (polarity / 10 min heat test)
    ../.venv/bin/python light_test.py fade    # ch1 fades up/down, then ch2, forever
    ../.venv/bin/python light_test.py 1       # only ch1 on (check which light is which)
    ../.venv/bin/python light_test.py 2       # only ch2 on
    ../.venv/bin/python light_test.py off     # both off
    ../.venv/bin/python light_test.py breathe      # ch1 breathes slowly (peak 50 %)
    ../.venv/bin/python light_test.py breathe 30   # same, peak 30 %
Ctrl+C turns both lights off.
"""
import math
import sys
import time

from smbus2 import SMBus

ADDR = 0x40
BULB_CH, STAMEN_CH = 1, 2
CHANNELS = {"bulb": BULB_CH, "stamen": STAMEN_CH}

MAX_BRIGHTNESS = 1.0   # set to 0.5-0.6 if the LEDs get hot after 10 min
FADE_SECONDS = 2.0
STEP_DELAY = 0.02
BREATH_SECONDS = 4.0   # one full in + out
BREATH_PEAK = 0.5      # brightest point of a breath (full on felt too bright)

MODE1, PRE_SCALE = 0x00, 0xFE
SLEEP, AUTO_INC = 0x10, 0x20
PRESCALE_50HZ = 121    # 25 MHz / (4096 * 50 Hz) - 1

bus = SMBus(1)


def wake_chip():
    """If nothing has started the chip yet (e.g. servo script not run since boot), start it at 50 Hz."""
    mode = bus.read_byte_data(ADDR, MODE1)
    if mode & SLEEP:
        bus.write_byte_data(ADDR, PRE_SCALE, PRESCALE_50HZ)   # prescale can only be set while asleep
        bus.write_byte_data(ADDR, MODE1, (mode & ~SLEEP) | AUTO_INC)
        time.sleep(0.001)
    else:
        bus.write_byte_data(ADDR, MODE1, mode | AUTO_INC)


def set_light(ch, brightness):
    """brightness 0.0-1.0 (capped at MAX_BRIGHTNESS)."""
    brightness = max(0.0, min(MAX_BRIGHTNESS, brightness))
    reg = 0x06 + 4 * ch    # LEDn_ON_L, ON_H, OFF_L, OFF_H
    if brightness >= 1.0:
        data = [0x00, 0x10, 0x00, 0x00]   # full-on bit
    elif brightness <= 0.0:
        data = [0x00, 0x00, 0x00, 0x10]   # full-off bit
    else:
        off = max(1, round(brightness * 4095))
        data = [0x00, 0x00, off & 0xFF, off >> 8]
    bus.write_i2c_block_data(ADDR, reg, data)


def all_off():
    for ch in CHANNELS.values():
        set_light(ch, 0)


def fade(ch, up):
    steps = int(FADE_SECONDS / STEP_DELAY)
    for i in range(steps + 1):
        t = i / steps if up else 1 - i / steps
        set_light(ch, MAX_BRIGHTNESS * t ** 2.2)   # gamma, so the fade looks even to the eye
        time.sleep(STEP_DELAY)


def run_on(channels):
    for ch in channels:
        set_light(ch, 1.0)
    names = ", ".join(f"ch{ch}" for ch in channels)
    print(f"{names} on at {MAX_BRIGHTNESS:.0%}. Not lit? swap that light's wires on OUT+ / OUT-.")
    print("Ctrl+C to turn off. Touch the LEDs at 10:00.")
    start = time.time()
    while True:
        m, s = divmod(int(time.time() - start), 60)
        print(f"  on for {m:02d}:{s:02d}" + ("   <- 10 min, check the heat" if m >= 10 else ""), end="\r")
        time.sleep(1)


def run_fade():
    all_off()
    print("fading ch1 (bulb), then ch2 (stamen). Ctrl+C to stop.")
    while True:
        for name, ch in CHANNELS.items():
            print(f"  {name} (ch{ch})      ", end="\r")
            fade(ch, up=True)
            fade(ch, up=False)
            time.sleep(0.3)


def breath_level(t):
    """0-1 over one breath: slow rise, short glow at the top, longer dim rest."""
    # exp(sin) curve: the shape most "breathing" LEDs use, softer than a plain sine
    x = math.exp(math.sin(2 * math.pi * t - math.pi / 2))
    return (x - 1 / math.e) / (math.e - 1 / math.e)


def run_breathe(channels, peak):
    all_off()
    print(f"breathing ch{', ch'.join(map(str, channels))}, peak {peak:.0%}, "
          f"{BREATH_SECONDS:.0f} s per breath. Ctrl+C to stop.")
    start = time.time()
    while True:
        level = breath_level(((time.time() - start) / BREATH_SECONDS) % 1)
        for ch in channels:
            set_light(ch, peak * level ** 2.2)   # gamma, so it looks even to the eye
        time.sleep(STEP_DELAY)


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else "fade"
    wake_chip()
    if arg == "breathe":
        peak = float(sys.argv[2]) / 100 if len(sys.argv) > 2 else BREATH_PEAK
        run_breathe([BULB_CH], peak)
        return
    if arg == "on":
        run_on([BULB_CH, STAMEN_CH])
    elif arg in ("1", "2"):
        all_off()
        run_on([int(arg)])
    elif arg == "off":
        all_off()
        print("both off")
    elif arg == "fade":
        run_fade()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        all_off()
        print("\nlights off")
    except OSError as e:
        sys.exit(f"I2C error ({e}) - is the Servo pHAT on and seen at 0x40? try: i2cdetect -y 1")
