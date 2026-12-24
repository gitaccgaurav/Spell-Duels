"""Reads the camera and finds the hand in the background, so the game stays smooth."""
import math
import threading
import time

import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision


class Tracker:
    def __init__(self, model):
        self.options = vision.HandLandmarkerOptions(
            base_options=python.BaseOptions(model_asset_path=str(model)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
        )
        self.cam = cv2.VideoCapture(0)
        if not self.cam.isOpened():
            raise SystemExit("Cannot open camera. Allow Terminal in camera settings.")
        self.cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.lock = threading.Lock()
        self.latest = None  # (number, frame, gap, position, time)
        self.error = None
        self.running = True
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        number, last_ms, failures = 0, -1, 0
        start = time.monotonic()
        try:
            with vision.HandLandmarker.create_from_options(self.options) as landmarker:
                while self.running:
                    ok, frame = self.cam.read()
                    if not ok:
                        failures += 1
                        if failures > 100:
                            raise RuntimeError("the camera stopped sending frames")
                        time.sleep(0.02)
                        continue
                    failures = 0
                    now = time.monotonic()
                    frame = cv2.flip(frame, 1)
                    if frame.shape[1] > 640:
                        scale = 640 / frame.shape[1]
                        frame = cv2.resize(frame, None, fx=scale, fy=scale)
                    h, w = frame.shape[:2]
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                    last_ms = max(last_ms + 1, int((now - start) * 1000))
                    result = landmarker.detect_for_video(image, last_ms)

                    gap = position = None
                    if result.hand_landmarks:
                        pts = result.hand_landmarks[0]
                        real = [(p.x, p.y, p.z) for p in result.hand_world_landmarks[0]]
                        palm = max(math.dist(real[0], real[9]), 1e-6)
                        gap = math.dist(real[4], real[8]) / palm
                        position = ((pts[4].x + pts[8].x) * w / 2,
                                    (pts[4].y + pts[8].y) * h / 2)
                    number += 1
                    with self.lock:
                        self.latest = (number, frame, gap, position, now)
        except Exception as error:  # shown by the main loop
            self.error = error

    def read(self):
        if self.error:
            raise SystemExit(f"Hand tracking failed: {self.error}")
        with self.lock:
            return self.latest

    def close(self):
        self.running = False
        self.thread.join(timeout=2)
        if not self.thread.is_alive():
            self.cam.release()
