# MyoElektra

A game controller worked by muscle signals, built for people with upper-limb loss.

One muscle (EMG) sensor on the forearm feeds a Teensy 4.1. The Teensy does all the signal
processing and shows up on the computer as a standard USB gamepad: tense the muscle and it pulls
the right trigger. Nothing has to be installed on the computer.

![The parts: electrodes, the SEN0240 sensor, the Teensy 4.1 and the USB cable to the PC](figures/fig_parts.jpg)

Capstone project for ELEC 594 at Rice University, fall 2026, by Alex Smith.

**The full write-up is the final report: [final_report.pdf](final_report.pdf)**

## Results so far

- **It is a real controller.** Steam lists the Teensy as a gamepad with no driver or app installed.
- **Recorded EMG.** A public recording from a person with a forearm amputation (NinaPro DB3) was
  played into the board in place of the sensor. The board detected 101 of 102 movements, with
  1.3 false presses per minute and a median of 0.2 s from signal rise to press.
- **Forearm.** Fist clenches worked the accelerator in a racing game while the keyboard did the
  steering. Electrode contact was not yet consistent between attempts; that is the next thing to fix.
- **Cost.** The Teensy and the sensor cost US$91 together.

## How it works

Everything below runs on the Teensy, in
[`sensor-lab/sketch/sensor_read/sensor_read.ino`](sensor-lab/sketch/sensor_read/sensor_read.ino):

1. **Read** the sensor 1000 times a second.
2. **Amplitude.** Every 0.1 s, take the highest reading minus the lowest (peak-to-peak).
3. **Resting level.** Measure the relaxed signal for the first 2 s, then keep following it slowly.
   This lets the same firmware keep working when the resting level changes from one session to the next.
4. **Press and release.** Press when the amplitude is above 2 times the resting level for
   2 windows in a row. Release when it is below 1.5 times the resting level for 3 windows in a row.

A press pulls the right trigger of the gamepad. The board also prints one line per window over
USB serial (amplitude, resting level, pressed or not), which is how the runs are logged.

## What is in this repo

| Path | What it is |
| --- | --- |
| [`final_report.pdf`](final_report.pdf), `final_report.tex` | the final report and its LaTeX source |
| [`figures/`](figures) | the figures of the report, and the two scripts that draw its plots and print its numbers |
| [`sensor-lab/`](sensor-lab) | the firmware (`sketch/sensor_read/`), wiring, bench notes and saved sensor runs (`captures/`) |
| [`tools/`](tools) | scripts that run on the computer: `nina_to_teensy.py` plays the recording into the board. `key_emg.py` and `demo.fish` belong to the outdated first gamepad test |
| [`emg-arm3d/`](emg-arm3d) | MyoArm3D: a local 3D app to look through the NinaPro recording, log the sensor and compare the two |
| [`MyoElektra/`](MyoElektra) | **outdated, kept only as a record:** the first gamepad test, driven by a made-up signal from the keyboard. It does not read the sensor and is not the current firmware |
| `main.tex`, `MyoElektra_Midterm_Report.pdf`, `fig1_system.png`, `fig2_pipeline.png` | the midterm report |

`sensor-lab/` and `emg-arm3d/` each have their own README.

## Build one

Parts: a Teensy 4.1, a DFRobot SEN0240 EMG sensor with its electrode, and a USB cable.

| SEN0240 | Teensy 4.1 |
| --- | --- |
| VCC | 3V3 |
| GND | GND |
| AOUT | A9 (pin 23) |

Upload the firmware with [arduino-cli](https://arduino.github.io/arduino-cli/) and the Teensy
board package, from the repo root:

```
arduino-cli board list
arduino-cli compile --upload -p <port> --fqbn teensy:avr:teensy41:usb=serialhid sensor-lab/sketch/sensor_read
```

`usb=serialhid` is what makes the Teensy a gamepad. Near the top of the sketch, `DATASET_MODE`
picks where the readings come from: set it to `false` to read the sensor. `true` makes the board
wait for readings from the computer (the dataset test below).

To use it, strap the electrode over the forearm muscle, plug the Teensy in and keep the arm relaxed
for 2 seconds. After that, a clench pulls the right trigger.

More on wiring, electrodes, the serial output and the gamepad layout (which axis is which, and the
SDL mapping for Linux) is in [`sensor-lab/README.md`](sensor-lab/README.md).

This is a student project, not a medical device. Stop if anything stings or irritates the skin.

## Repeat the dataset test

The recording is NinaPro DB3, subject 1, exercise 1 (`S1_E1_A1.mat`). It is not in this repo; it
comes from ninapro.hevs.ch. Put it at `Nina Dataset/s1_0/DB3_s1/S1_E1_A1.mat`.

On the board (Linux; about 15 minutes, because the recording is played at its real speed):

1. Set `DATASET_MODE` to `true` in the sketch and upload it.
2. Run the helper script from the repo root:

   ```
   python tools/nina_to_teensy.py
   ```

   It sends channel 9 of the recording to the Teensy as if it were the sensor, reads the board's
   answer for every window, and prints the score at the end.

Without a board:

```
python figures/replay.py "Nina Dataset/s1_0/DB3_s1/S1_E1_A1.mat"
python figures/make_figures.py "Nina Dataset/s1_0/DB3_s1/S1_E1_A1.mat"
```

`replay.py` is a software copy of the firmware's detection rules; it prints the dataset numbers of
the report. `make_figures.py` redraws Fig. 2, 4 and 5. The forearm plot (Fig. 5) reads
`sensor-lab/captures/2026-12-01_gel_forearm_fists_49s/recorded.csv`.

Python packages: numpy and scipy for all three scripts, pyserial for the board run, matplotlib for
the figures.

## Rebuild the report

`final_report.tex` is the source and `final_report.pdf` is the built report. To rebuild the PDF,
run this twice from the repo root:

```
pdflatex final_report.tex
```

It uses the IEEE conference class (`IEEEtran.cls`, in the repo). The references are inside the
`.tex` file, so there is no `.bib` file and no BibTeX step.

| File | What it is |
| --- | --- |
| `figures/fig_parts.jpg` | Fig. 1: a photo of the parts, with labels drawn on it |
| `figures/fig_detection.pdf`, `fig_dataset.pdf`, `fig_arm.pdf` | Fig. 2, 4 and 5: drawn by `figures/make_figures.py` |
| `fig3_steam.png` | Fig. 3: a screenshot (in the repo root, shared with the midterm report) |

## What is next

The project continues in the spring semester: electrode tests until the forearm signal is
consistent, then more inputs (a second contraction strength or a second sensor), then driving real
devices such as a radio-controlled car or a drone.

## Timeline

<img width="1570" height="963" alt="image" src="<img width="1350" height="1194" alt="image" src="<img width="1350" height="1194" alt="image" src="https://github.com/user-attachments/assets/f27ec2ec-503a-4a3c-b712-54b3385c56d9" />
" />
" />
