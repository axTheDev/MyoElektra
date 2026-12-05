# sensor-lab

The firmware of the project and the bench work behind it. This folder began as a
sandbox for bringing up the **SEN0240 EMG sensor**; the sketch in
`sketch/sensor_read/` is now the firmware described in the final report
(`../final_report.pdf`).

Design rule: **the firmware is the pipeline, Python is a dumb window.** Every
processing stage (baseline, envelope, threshold) lives in the sketch and is
emitted as a test point each 0.1 s window. The Python viewer is only allowed to
split strings and plot — never to compute signal content. That forces all the
real learning into C++, which is the language the shipped product runs on.

| Path | What it is |
| --- | --- |
| `sketch/sensor_read/` | the firmware: `sensor_read.ino` (the signal chain) and `controller.h/.cpp` (the USB gamepad output) |
| `sketch/backups/` | earlier versions of those files |
| `captures/` | saved sensor runs, each one described in `captures/README.md` |
| `PIPELINE.md`, `notes.md` | the signal-chain map and the bench notebook of the first sessions (November) |
| `tools/` | `view_live.py`, a viewer that was planned and never written (see the end of this page) |

## Wiring

| SEN0240 pin | Wire | Teensy 4.1 | notes |
| --- | --- | --- | --- |
| VCC | red | 3V3 | board accepts 3.3–5.5 V; 3V3 keeps one rail |
| GND | black | GND | |
| AOUT | blue | **pin 23 / A9** | analog out, 0–3.0 V centered on 1.5 V (reads ~1857 counts) |

Electrodes: the SEN0240 uses one patch of three dry metal plates, no gel. Strap
it snugly on a large area of bare skin over the muscle, aligned with the muscle
direction (per the DFRobot wiki). Clean the skin first; a slightly damp wipe can
lower contact resistance. Disposable gel pads on a three-lead cable (SparkFun
CAB-12970), plugged into the same sensor, were also used.

Mains hum: a large, regular swing at rest (~600 counts peak-to-peak, nearly all
60/120/180 Hz) means the signal is mostly hum, usually from poor electrode
contact. Fix the contact, run the laptop on battery with the charger unplugged,
and keep the cable away from power bricks. The mean does not change with a
flex: EMG is AC around 1.5 V, so a flex shows up as a bigger swing.

Safety: this is an educational dev rig, not a medical device. Stop if anything
stings or irritates the skin.

## Serial output (sketch → computer)

One line per 0.1 s window (10 lines a second): three whole numbers, comma
separated, in the order `env,floor,flex`. For example:

```
412,185,0
```

| field | meaning |
| --- | --- |
| `env` | peak-to-peak of the last 100 readings: highest minus lowest, in counts (0–4095) |
| `floor` | the resting level the sketch is using, in counts; 0 until the first 2 s have been measured |
| `flex` | 1 while the press is on, else 0 |

Lines that start with `#` are messages, not data: the startup line, warnings,
and `# floor=185` after each measurement of the resting level.

Computer → sketch: the letter `c` measures the resting level again (keep the
arm relaxed for 2 s). In DATASET mode the sketch also takes the readings
themselves over serial, one number per line.

## Build & flash (firmware)

From the repo root (one level up from this folder):

```fish
arduino-cli board list        # find the port
arduino-cli compile --upload -p <port> --fqbn teensy:avr:teensy41:usb=serialhid sensor-lab/sketch/sensor_read
```

`usb=serialhid` ("Serial + Keyboard + Mouse + Joystick") is required: the sketch
sends each press as a USB gamepad through `controller.h/.cpp`. Without it
`Joystick` doesn't exist and the build fails.

Near the top of `sensor_read.ino`, `DATASET_MODE` picks where the readings come
from. Change the word and upload again:

- `false`: the sensor on pin A9 (the normal mode)
- `true`: numbers sent by the computer, one per line. `../tools/nina_to_teensy.py`
  uses this to play the NinaPro recording into the board (the dataset test of
  the report).

## As a game controller

The Teensy shows up as a generic USB gamepad ("Teensyduino Serial/Keyboard/Mouse/Joystick").
While the press is on, the right trigger is pulled all the way. Nothing else moves.

Axes: left stick = X/Y, LT = Z, RT = Rz, right stick = the two sliders. Linux only
shows the first slider, so right stick Y is missing there. Steam's guessed layout
for this generic pad is wrong; the correct SDL mapping is:

```
03000b85c01600008704000011010000,Serial/Keyboard/Mouse/Joystick,a:b0,b:b1,x:b2,y:b3,leftshoulder:b4,rightshoulder:b5,back:b6,start:b7,leftstick:b8,rightstick:b9,leftx:a0,lefty:a1,lefttrigger:a2,righttrigger:a3,rightx:a4,dpup:h0.1,dpright:h0.2,dpdown:h0.4,dpleft:h0.8,platform:Linux,
```

## Watching and saving the signal

The MyoArm3D app in `../emg-arm3d` (bench mode) reads the serial lines, draws
them live and saves runs into `captures/`. `tools/view_live.py` was the first
plan for a viewer and was never written.

## Status

Built and used for the final report: 1 kHz sampling, 0.1 s peak-to-peak
windows, the resting-level rule, press and release on two separate lines
(2 times and 1.5 times the resting level), the gamepad output and DATASET mode.
The reason for each rule is in the comments of `sensor_read.ino`.

Next (spring semester): electrode tests until the forearm signal is consistent,
then a second input.
