# Hand Gesture Controlled Robot (Raspberry Pi + ESP32)

Control a 4-motor robot car with hand signs. The Raspberry Pi reads your hand through a USB camera
using MediaPipe, turns the gesture into a command, and sends it to an ESP32 over USB serial.
The ESP32 drives the motors. A live video view is streamed with Flask.

## Gestures

| Gesture | Command sent |
|---|---|
| V sign | `FORWARD,70` |
| Fist | `BACKWARD,70` |
| Point left | `LEFT,70` |
| Point right | `RIGHT,70` |
| Open palm | `STOP,0` |
| Unknown / no hand | `STOP,0` |

- A gesture must be seen for **4 frames in a row** before it is used (`STABLE_FRAMES`).
- If the hand disappears, the robot stops **at once**.
- A finger counts as extended when its tip is farther from the wrist than its middle joint.
- A command is only sent when it changes.

## Hardware

- Raspberry Pi (Python 3)
- USB camera
- ESP32, connected to the Pi by USB
- Motor drivers + 4 DC motors (M1, M2 = left side, M3, M4 = right side)

### ESP32 wiring

| Motor | DIR1 | DIR2 | PWM |
|---|---|---|---|
| M1 | 25 | 26 | 33 |
| M2 | 32 | 27 | 14 |
| M3 | 21 | 18 | 5 |
| M4 | 23 | 22 | 19 |

M2 is wired the other way round, so it is marked `inverted` in the sketch.
If a motor spins the wrong way, flip its `inverted` value instead of rewiring.

## Serial protocol

One line per command at **115200 baud**:

```
DIRECTION,SPEED\n
```

`DIRECTION` is `FORWARD`, `BACKWARD`, `LEFT`, `RIGHT` or `STOP`. `SPEED` is 0–100
(mapped to PWM 0–255 at 20 kHz). `STOP` must use speed `0`.

You can test the ESP32 alone from the Arduino Serial Monitor (115200, newline) by typing `FORWARD,50`.

## Setup

### 1. ESP32

1. Open `esp32_motor/esp32_motor.ino` in Arduino IDE.
2. Board: **ESP32 Dev Module** (works with ESP32 core 2.x and 3.x).
3. Upload.

### 2. Raspberry Pi

```bash
python3 -m venv myenv312
source myenv312/bin/activate
pip install opencv-python mediapipe pyserial flask
```

Download `hand_landmarker.task` from the MediaPipe Hand Landmarker page and put it next to
`gesture_robot.py`.

Check the serial port and edit `SERIAL_PORT` if needed:

```bash
ls /dev/ttyUSB* /dev/ttyACM*
```

## Run

```bash
python gesture_robot.py
```

Open `http://<pi-ip>:5000` in a browser on the same Wi-Fi to see the live view.
Press `Ctrl+C` to quit — the robot is sent `STOP,0` on exit.

## Flowchart

<img width="2430" height="3440" alt="image" src="https://github.com/user-attachments/assets/e1fff0e0-8057-4fd7-aaf8-f52d865ffb28" />

## DEMO

<p align="center">
  <a href="https://www.youtube.com/watch?v=J-yrOk-HdPg">
    <img src="https://img.youtube.com/vi/J-yrOk-HdPg/hqdefault.jpg" alt="Watch the video" width="600">
  </a>
</p>
## Settings

| Setting | File | Default | Meaning |
|---|---|---|---|
| `SPEED` | gesture_robot.py | 70 | Motor speed for all moves (0–100) |
| `STABLE_FRAMES` | gesture_robot.py | 4 | Frames a gesture must hold |
| `min_hand_detection_confidence` | gesture_robot.py | 0.7 | Higher = fewer false hands |
| `PWM_FREQ` | esp32_motor.ino | 20000 | Motor PWM frequency (Hz) |

## Project structure

```
.
├── gesture_robot.py
├── hand_landmarker.task      # download separately
├── esp32_motor/
│   └── esp32_motor.ino
├── README.md
└── docs/
    └── gesture_flowchart.png
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `Cannot open USB camera` | Check `ls /dev/video*`; close other apps using the camera |
| Serial permission denied | `sudo usermod -aG dialout $USER`, then log out and in |
| Robot jumps on start | Normal: the ESP32 resets when the port opens (2 s wait) |
| Gesture flickers | Raise `STABLE_FRAMES` or improve lighting |
| Robot turns the wrong way | Swap `LEFT`/`RIGHT` in `drive()` or flip a motor's `inverted` |
| `ledcSetup` not declared | Old sketch on ESP32 core 3.x — use this sketch, it handles both |
