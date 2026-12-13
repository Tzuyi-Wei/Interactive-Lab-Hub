"""The flower's eye: the Pi's USB camera sees who comes close and where their hands are.

Runs on the Pi (start_demo.sh starts it). Nothing is recorded or saved; only these leave:
    /seen 1|0    -> the Mac, port 7100 (flower_brain.py): a face is within about 1 m
    /hands n x0 y0 vx0 vy0 x1 y1 vx1 vy1  -> the Mac, port 7001 (TouchDesigner):
                 palm centres 0-1 (as on screen, y down), speeds, then pinch p0 p1 (0-1),
                 like hand_tracker.py
    silhouette   -> the Mac, port 7003 (TouchDesigner): a small mask of where the person is
                 (UDP packet: b"MSK1", width, height, then width*height bytes 0-255, top row first)
This webcam already gives a mirror image, so nothing is flipped (--mirror flips it if
the dots ever move the wrong way).
"Close" = the face is at least NEAR of the picture's width (a face is ~16 cm wide;
with this webcam that is ~11% of the width at 1 m). Watch the log and change NEAR if needed.

Run on the Pi (from ~/flower/code):
    ../.venv/bin/python pi_camera.py --mac 100.110.153.213
    (over ssh the Mac's address is found by itself)
Models: ../models/blaze_face_short_range.tflite and ../models/hand_landmarker.task
"""
import argparse
import os
import socket
import struct
import signal
import subprocess
import time
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from pythonosc.udp_client import SimpleUDPClient

from hand_tracker import MAX_HANDS, Tracks, palm_centre, pinch_amount

MODELS = Path(__file__).resolve().parent.parent / "models"
FACE_MODEL = MODELS / "blaze_face_short_range.tflite"
HAND_MODEL = MODELS / "hand_landmarker.task"
BODY_MODEL = MODELS / "selfie_segmenter_landscape.tflite"
SILHOUETTE_PORT = 7003
MASK_SIZE = (96, 72)  # silhouette sent to TouchDesigner (it smooths it up to the screen)
MASK_EVERY = 2       # find the person's outline every 2nd frame
BRAIN_PORT = 7100
TD_PORT = 7001
NEAR = 0.08          # face width / picture width that counts as "close" (~1.4 m)
BODY_NEAR = 0.12     # or: the person's outline fills at least this much of the picture (less is seen in a dark room)
COME_AFTER = 0.4     # seconds a close face must be seen before we say someone is here
GONE_AFTER = 3.0     # seconds without a close face before we say they left
FACE_EVERY = 3       # look for faces every 3rd frame (hands every frame)
SEND_EVERY = 1 / 30
# a dark room (projection!): the camera's own gain up, and the picture brightened before looking at it
CAMERA_SETTINGS = "gain=63,backlight_compensation=1,gamma=180,power_line_frequency=2"
WANT_BRIGHT = 110    # average brightness the detectors get (0-255)
MOST_GAIN = 6.0


def brighten(frame):
    """Returns the frame, brightened if it is dark, and how bright it was."""
    level = float(frame[::8, ::8].mean())
    gain = min(MOST_GAIN, WANT_BRIGHT / max(level, 1.0))
    return (cv2.convertScaleAbs(frame, alpha=gain) if gain > 1.15 else frame), level


def stop_on_term(*_):
    raise KeyboardInterrupt


def main():
    signal.signal(signal.SIGTERM, stop_on_term)
    p = argparse.ArgumentParser()
    p.add_argument("--mac", default=(os.environ.get("SSH_CLIENT") or "").split(" ")[0],
                   help="the Mac's IP address (default: the computer this ssh session came from)")
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--near", type=float, default=NEAR)
    p.add_argument("--mirror", action="store_true", help="flip left/right (if hands move the wrong way)")
    args = p.parse_args()
    if not args.mac:
        raise SystemExit("give the Mac's address: --mac 1.2.3.4")
    for model in (FACE_MODEL, HAND_MODEL, BODY_MODEL):
        if not model.exists():
            raise SystemExit(f"model missing: {model}")

    cam = cv2.VideoCapture(args.camera, cv2.CAP_V4L2)
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cam.set(cv2.CAP_PROP_BUFFERSIZE, 1)     # always the newest picture, no lag
    try:     # (some cameras don't have these settings)
        subprocess.run(["v4l2-ctl", "-d", f"/dev/video{args.camera}", "-c", CAMERA_SETTINGS], timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        pass
    ok, frame = cam.read()
    if not ok:
        raise SystemExit("no camera image - is the USB camera plugged in? (try --camera 1)")

    vision = mp.tasks.vision
    faces = vision.FaceDetector.create_from_options(vision.FaceDetectorOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(FACE_MODEL)),
        running_mode=vision.RunningMode.VIDEO,
        min_detection_confidence=0.45))
    hands_model = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(HAND_MODEL)),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=MAX_HANDS,
        min_hand_detection_confidence=0.35,   # (a waving hand is blurred)
        min_hand_presence_confidence=0.35,
        min_tracking_confidence=0.35))
    body = vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(BODY_MODEL)),
        running_mode=vision.RunningMode.VIDEO,
        output_confidence_masks=True,
        output_category_mask=False))
    silhouette = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    mask = np.zeros(MASK_SIZE[::-1], np.float32)
    brain = SimpleUDPClient(args.mac, BRAIN_PORT)
    td = SimpleUDPClient(args.mac, TD_PORT)
    tracks = Tracks()
    start = time.time()
    present, near_since, last_near = False, None, 0.0
    biggest = 0.0
    last_seen_send = last_hand_send = last_print = 0.0
    frames = 0
    print(f"camera eye -> brain {args.mac}:{BRAIN_PORT}, hands -> TouchDesigner {args.mac}:{TD_PORT}, "
          f"close = face >= {args.near:.0%} of the width", flush=True)
    try:
        while True:
            ok, frame = cam.read()
            if not ok:
                time.sleep(0.01)
                continue
            if args.mirror:
                frame = cv2.flip(frame, 1)
            frame, level = brighten(frame)
            now = time.time()
            stamp = int((now - start) * 1000)
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            frames += 1

            if frames % FACE_EVERY == 0:
                found = faces.detect_for_video(image, stamp).detections
                biggest = max((d.bounding_box.width / frame.shape[1] for d in found), default=0.0)
                body_size = float((mask > 0.5).mean())   # from the outline (works when the face is turned away)
                if biggest >= args.near or body_size >= BODY_NEAR:
                    last_near = now
                    near_since = near_since or now
                else:
                    near_since = None
            changed = False
            if not present and near_since and now - near_since >= COME_AFTER:
                present = changed = True
            elif present and now - last_near > GONE_AFTER:
                present, changed = False, True
            if changed:
                print(f"{'someone close' if present else 'gone'} (face {biggest:.0%} of the width, "
                      f"body {float((mask > 0.5).mean()):.0%} of the picture)", flush=True)
            if changed or now - last_seen_send > 1.0:
                brain.send_message("/seen", int(present))
                last_seen_send = now

            result = hands_model.detect_for_video(image, stamp)
            # palm_centre mirrors x for a normal webcam; this one is mirrored already: undo it
            hands = tracks.update([(1.0 - x, y) for x, y in map(palm_centre, result.hand_landmarks)], now,
                                  [pinch_amount(h) for h in result.hand_landmarks])
            if now - last_hand_send >= SEND_EVERY:
                msg = [len(hands)]
                for i in range(MAX_HANDS):
                    h = hands[i] if i < len(hands) else None
                    msg += [h["x"], h["y"], h["vx"], h["vy"]] if h else [0.0, 0.0, 0.0, 0.0]
                msg += [hands[i]["pinch"] if i < len(hands) else 0.0 for i in range(MAX_HANDS)]
                td.send_message("/hands", [float(v) for v in msg])
                last_hand_send = now

            if frames % MASK_EVERY == 0:
                person = body.segment_for_video(image, stamp).confidence_masks[0].numpy_view()
                small = cv2.resize(person, MASK_SIZE, interpolation=cv2.INTER_AREA)
                mask += 0.6 * (small - mask)          # a little smoothing: the outline doesn't flicker
                data = (np.clip(mask, 0, 1) * 255).astype(np.uint8).tobytes()
                try:
                    silhouette.sendto(b"MSK1" + struct.pack("<HH", *MASK_SIZE) + data,
                                      (args.mac, SILHOUETTE_PORT))
                except OSError:
                    pass

            if now - last_print > 5:
                fps = frames / (now - last_print) if last_print else 0
                print(f"{fps:.0f} fps  biggest face {biggest:.0%}  hands {len(hands)}  "
                      f"person {float((mask > 0.5).mean()):.0%} of the picture  "
                      f"{'someone close' if present else 'nobody'}  brightness {level:.0f}", flush=True)
                frames, last_print = 0, now
    except KeyboardInterrupt:
        pass
    finally:
        brain.send_message("/seen", 0)
        td.send_message("/hands", [0.0] * (1 + 5 * MAX_HANDS))
        cam.release()
        print("camera stopped", flush=True)


if __name__ == "__main__":
    main()
