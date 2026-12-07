import os
import time
import threading

import cv2
import mediapipe as mp
import serial
from flask import Flask, Response
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

# Settings
MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hand_landmarker.task")
SERIAL_PORT = "/dev/ttyUSB0"
BAUD_RATE = 115200
SPEED = 70
STABLE_FRAMES = 4

COMMANDS = {
    "V SIGN": f"FORWARD,{SPEED}",
    "FIST": f"BACKWARD,{SPEED}",
    "POINT LEFT": f"LEFT,{SPEED}",
    "POINT RIGHT": f"RIGHT,{SPEED}",
    "OPEN PALM": "STOP,0",
    "UNKNOWN": "STOP,0",
    "NO HAND": "STOP,0",
}

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]

# Setup
app = Flask(__name__)

ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
time.sleep(2)  # ESP32 resets when the port opens

cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
if not cap.isOpened():
    raise SystemExit("Error: cannot open USB camera")

latest_jpeg = None
lock = threading.Lock()
stop_event = threading.Event()


# Gesture recognition
def dist(a, b):
    return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5


def finger_extended(lm, tip, pip):
    return dist(lm[tip], lm[0]) > dist(lm[pip], lm[0])


def recognize_gesture(lm):
    index = finger_extended(lm, 8, 6)
    middle = finger_extended(lm, 12, 10)
    ring = finger_extended(lm, 16, 14)
    pinky = finger_extended(lm, 20, 18)

    if index and middle and ring and pinky:
        return "OPEN PALM"
    if index and middle and not ring and not pinky:
        return "V SIGN"
    if not index and not middle and not ring and not pinky:
        return "FIST"
    if index and not middle and not ring and not pinky:
        dx = lm[8].x - lm[5].x
        dy = lm[8].y - lm[5].y
        if abs(dx) > abs(dy):
            return "POINT LEFT" if dx < 0 else "POINT RIGHT"
    return "UNKNOWN"


def draw_hand(frame, lm):
    h, w, _ = frame.shape
    pts = [(int(p.x * w), int(p.y * h)) for p in lm]
    for a, b in HAND_CONNECTIONS:
        cv2.line(frame, pts[a], pts[b], (255, 255, 255), 2)
    for pt in pts:
        cv2.circle(frame, pt, 4, (0, 255, 0), -1)


# Vision + serial worker
def worker():
    global latest_jpeg
    last_sent = None
    candidate = None
    candidate_count = 0
    current_gesture = "NO HAND"
    last_ts = 0

    options = vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=0.7,
        min_tracking_confidence=0.6,
    )
    landmarker = vision.HandLandmarker.create_from_options(options)

    try:
        while not stop_event.is_set():
            ret, frame = cap.read()
            if not ret:
                print("Failed to capture frame")
                break

            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

            ts = int(time.monotonic() * 1000)  # must strictly increase
            if ts <= last_ts:
                ts = last_ts + 1
            last_ts = ts

            result = landmarker.detect_for_video(mp_image, ts)

            if result.hand_landmarks:
                lm = result.hand_landmarks[0]
                draw_hand(frame, lm)
                detected = recognize_gesture(lm)
            else:
                detected = "NO HAND"

            # NO HAND stops at once; others must be stable
            if detected == "NO HAND":
                current_gesture = "NO HAND"
                candidate, candidate_count = None, 0
            elif detected == candidate:
                candidate_count += 1
                if candidate_count >= STABLE_FRAMES:
                    current_gesture = detected
            else:
                candidate, candidate_count = detected, 1

            command = COMMANDS[current_gesture]
            if command != last_sent:
                ser.write((command + "\n").encode())
                print("Sent:", command)
                last_sent = command

            cv2.putText(frame, f"Gesture: {current_gesture}", (10, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            cv2.putText(frame, f"Command: {command}", (10, 80),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)

            ok, buffer = cv2.imencode(".jpg", frame)
            if ok:
                with lock:
                    latest_jpeg = buffer.tobytes()
    finally:
        landmarker.close()


# Flask
def generate_frames():
    while True:
        with lock:
            frame_bytes = latest_jpeg
        if frame_bytes is None:
            time.sleep(0.05)
            continue
        yield (b"--frame\r\n"
               b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n")
        time.sleep(0.03)


@app.route("/")
def index():
    return """
    <html>
    <head><title>Hand Gesture Robot</title></head>
    <body style="text-align:center; font-family:Arial;">
        <h2>Hand Gesture Controlled Robot</h2>
        <img src="/video_feed" width="640">
    </body>
    </html>
    """


@app.route("/video_feed")
def video_feed():
    return Response(generate_frames(),
                    mimetype="multipart/x-mixed-replace; boundary=frame")


if __name__ == "__main__":
    t = threading.Thread(target=worker, daemon=True)
    t.start()
    try:
        app.run(host="0.0.0.0", port=5000, threaded=True)
    finally:
        stop_event.set()
        t.join(timeout=2)
        ser.write(b"STOP,0\n")
        ser.close()
        cap.release()
