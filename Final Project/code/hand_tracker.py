"""Hand tracking for the ball of lights: the Mac camera -> where the hands are -> TouchDesigner.

Runs MediaPipe's hand landmarker offline on the Mac. Nothing is recorded or saved;
only the palm positions and speeds leave this script, as OSC to TouchDesigner:
    /hands  n  x0 y0 vx0 vy0  x1 y1 vx1 vy1  p0 p1
    n = hands seen (0-2); x, y = palm centre 0-1 (mirrored like a mirror, y down);
    vx, vy = palm speed in screen widths/heights per second; p = pinch 0-1. Unused hands are 0.
TouchDesigner (td_setup_emotion.py) lets the lights flow around the hands during bloom.

Run (from this folder, with the Mac venv):
    ../mac-venv/bin/python hand_tracker.py             # camera 0
    ../mac-venv/bin/python hand_tracker.py --preview   # also show the camera with the hands marked
    ../mac-venv/bin/python hand_tracker.py --camera 1  # another camera
The first run asks for camera permission (System Settings > Privacy & Security > Camera
for the Terminal app). Model: ../models/hand_landmarker.task
"""
import argparse
import math
import signal
import time
from pathlib import Path

import cv2
import mediapipe as mp
from pythonosc.udp_client import SimpleUDPClient

MODEL = Path(__file__).resolve().parent.parent / "models" / "hand_landmarker.task"
TD = ("127.0.0.1", 7001)
MAX_HANDS = 2
PALM = (0, 5, 9, 13, 17)     # wrist + finger bases: a steady "palm centre"
SMOOTH = 0.5                 # 0-1, position smoothing (higher = follows faster, jitterier)
SPEED_SMOOTH = 0.35
SEND_EVERY = 1 / 30


def palm_centre(landmarks):
    x = sum(landmarks[i].x for i in PALM) / len(PALM)
    y = sum(landmarks[i].y for i in PALM) / len(PALM)
    return 1.0 - x, y                       # mirror: your right hand moves to the right


def pinch_amount(landmarks):
    """0 = open hand, 1 = thumb tip touching the index tip (grabbing a line in TouchDesigner)."""
    tip = math.hypot(landmarks[4].x - landmarks[8].x, landmarks[4].y - landmarks[8].y)
    size = math.hypot(landmarks[0].x - landmarks[9].x, landmarks[0].y - landmarks[9].y) or 1e-3
    return min(1.0, max(0.0, (0.55 - tip / size) / 0.25))


class Tracks:
    """Keeps each hand's smoothed position and speed, matching hands frame to frame."""

    def __init__(self):
        self.hands = []    # dicts: x, y, vx, vy, seen

    def update(self, points, now, pinches=None):
        new = []
        free = list(self.hands)
        for k, (x, y) in enumerate(points):
            pinch = pinches[k] if pinches else 0.0
            best = min(free, key=lambda h: (h["x"] - x) ** 2 + (h["y"] - y) ** 2, default=None)
            if best is not None and math.hypot(best["x"] - x, best["y"] - y) < 0.3:
                free.remove(best)
                dt = max(1e-3, now - best["seen"])
                sx = best["x"] + SMOOTH * (x - best["x"])
                sy = best["y"] + SMOOTH * (y - best["y"])
                vx = (sx - best["x"]) / dt
                vy = (sy - best["y"]) / dt
                best.update(x=sx, y=sy, seen=now, pinch=pinch,
                            vx=best["vx"] + SPEED_SMOOTH * (vx - best["vx"]),
                            vy=best["vy"] + SPEED_SMOOTH * (vy - best["vy"]))
                new.append(best)
            else:
                new.append(dict(x=x, y=y, vx=0.0, vy=0.0, seen=now, pinch=pinch))
        # keep a hand for a moment after it disappears, so one missed frame doesn't drop it
        new += [h for h in free if now - h["seen"] < 0.25]
        self.hands = new[:MAX_HANDS]
        return self.hands


def stop_on_term(*_):
    raise KeyboardInterrupt   # start_demo.sh stops us with SIGTERM: clean up the same way as Ctrl+C


def main():
    signal.signal(signal.SIGTERM, stop_on_term)
    p = argparse.ArgumentParser()
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--preview", action="store_true", help="show the camera image with the hands marked")
    args = p.parse_args()

    if not MODEL.exists():
        raise SystemExit(f"hand model missing: {MODEL}")
    cam = cv2.VideoCapture(args.camera)
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    ok, frame = cam.read()
    if not ok:
        raise SystemExit("no camera image - allow camera access for Terminal in System Settings > "
                         "Privacy & Security > Camera, or try --camera 1")

    vision = mp.tasks.vision
    options = vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL)),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=MAX_HANDS,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5)
    td = SimpleUDPClient(*TD)
    tracks = Tracks()
    start = time.time()
    last_send = last_print = 0.0
    frames = 0
    print(f"tracking hands -> TouchDesigner {TD[0]}:{TD[1]}  (Ctrl+C to stop)", flush=True)
    with vision.HandLandmarker.create_from_options(options) as landmarker:
        try:
            while True:
                ok, frame = cam.read()
                if not ok:
                    time.sleep(0.01)
                    continue
                now = time.time()
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                result = landmarker.detect_for_video(image, int((now - start) * 1000))
                points = [palm_centre(h) for h in result.hand_landmarks]
                hands = tracks.update(points, now, [pinch_amount(h) for h in result.hand_landmarks])
                frames += 1

                if now - last_send >= SEND_EVERY:
                    msg = [len(hands)]
                    for i in range(MAX_HANDS):
                        h = hands[i] if i < len(hands) else None
                        msg += [h["x"], h["y"], h["vx"], h["vy"]] if h else [0.0, 0.0, 0.0, 0.0]
                    msg += [hands[i]["pinch"] if i < len(hands) else 0.0 for i in range(MAX_HANDS)]
                    td.send_message("/hands", [float(v) for v in msg])
                    last_send = now
                if now - last_print > 2:
                    desc = "  ".join(f"({h['x']:.2f},{h['y']:.2f}) speed {math.hypot(h['vx'], h['vy']):.1f}"
                                     for h in hands) or "no hands"
                    print(f"{frames / (now - last_print if last_print else now - start):.0f} fps  {desc}", flush=True)
                    frames, last_print = 0, now

                if args.preview:
                    view = cv2.flip(frame, 1)
                    hgt, wid = view.shape[:2]
                    for h in hands:
                        cv2.circle(view, (int(h["x"] * wid), int(h["y"] * hgt)), 18, (80, 220, 255), 3)
                    cv2.imshow("hands (Esc to close)", view)
                    if cv2.waitKey(1) == 27:
                        break
        except KeyboardInterrupt:
            pass
        finally:
            td.send_message("/hands", [0.0] * (1 + 5 * MAX_HANDS))
            cam.release()
            cv2.destroyAllWindows()
            print("stopped")


if __name__ == "__main__":
    main()
