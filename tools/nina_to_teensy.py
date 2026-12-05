#!/usr/bin/env python3
"""Play one NinaPro channel into the Teensy, as if it were the sensor.

The sketch must be in DATASET mode (DATASET_MODE = true, then upload).
Close the app's stream first: only one program can use the port.

Run with the app's Python (it has pyserial and scipy), from the repo root:

    emg-arm3d/.venv/bin/python tools/nina_to_teensy.py                 # real time, about 15 minutes
    emg-arm3d/.venv/bin/python tools/nina_to_teensy.py --speed 20      # same data, about 1 minute
    emg-arm3d/.venv/bin/python tools/nina_to_teensy.py --channel 10    # another channel (1 to 12)
    emg-arm3d/.venv/bin/python tools/nina_to_teensy.py --mirror        # also show the run live in the app

--mirror: the board's answers are copied to a second, made-up port (/tmp/nina_mirror).
Start the app on that port and it draws the run like a sensor run:

    MYOARM_PORT=/tmp/nina_mirror emg-arm3d/run.sh
"""
import argparse, glob, os, pty, sys, time, tty
import numpy as np
import serial
from scipy.io import loadmat

# the dataset file, found from where this script is (tools/ sits next to "Nina Dataset/")
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = os.path.join(REPO, "Nina Dataset", "s1_0", "DB3_s1", "S1_E1_A1.mat")

ap = argparse.ArgumentParser()
ap.add_argument("--channel", type=int, default=9)     # 9 = finger flexor (FDS)
ap.add_argument("--speed", type=float, default=1.0)   # 1 = real time
ap.add_argument("--mirror", action="store_true")      # copy the board's answers to /tmp/nina_mirror for the app
args = ap.parse_args()

# 1. load. the dataset is 2000 readings a second, the board wants 1000: take every second one.
mat = loadmat(FILE)
volts = mat["emg"][::2, args.channel - 1]
moving = mat["restimulus"].ravel()[::2] > 0           # the answer key: True while the hand moves

# 2. cut into windows of 100 readings (0.1 s), the same windows the board makes.
count = len(volts) // 100
volts = volts[:count * 100].reshape(count, 100)
key = moving[:count * 100].reshape(count, 100).mean(axis=1) > 0.5   # per window: moving or rest

# 3. volts -> counts 0..4095, centred on 2048.
#    scale: a resting window gets a p2p of about 150 counts, like a quiet real sensor.
rest_p2p = np.median(np.ptp(volts[key == False], axis=1))
gain = 150 / rest_p2p
counts = np.clip(2048 + volts * gain, 0, 4095).astype(int)
print(f"channel {args.channel}: {count/10:.0f} s, gain {gain:.0f} counts per volt, "
      f"{(counts == 0).mean()*100 + (counts == 4095).mean()*100:.2f} % of readings clipped")

# 3b. --mirror only: make the second port that the app reads.
mirror = None
if args.mirror:
    MIRROR = "/tmp/nina_mirror"
    mirror, app_end = pty.openpty()                    # a pair of connected ends: ours, and the app's
    tty.setraw(app_end)                                # plain bytes, no echo
    if os.path.islink(MIRROR):
        os.remove(MIRROR)
    os.symlink(os.ttyname(app_end), MIRROR)            # a fixed name for the app's end
    os.close(app_end)                                  # the app must be the only one holding its end
    os.set_blocking(mirror, False)                     # never wait for the app
    print(f"mirror port ready. start the app with:  MYOARM_PORT={MIRROR} emg-arm3d/run.sh")
    input("start the serial stream in the app, then press Enter here to begin ")

# 4. send window by window. after each window the board answers one line: env,floor,flex
port = sorted(glob.glob("/dev/ttyACM*"))[0]
ser = serial.Serial(port, 115200, timeout=2)
ser.reset_input_buffer()
ser.write(b"c")                                        # measure the resting level on the first 2 s
flex = []
start = time.time()
for w in range(count):
    ser.write(("\n".join(map(str, counts[w])) + "\n").encode())
    while True:                                        # read until the data line comes
        line = ser.readline().decode(errors="replace").strip()
        if line == "":
            sys.exit(f"no answer from the board at window {w}. is the sketch in DATASET mode?")
        if not line.startswith("#"):
            break
    flex.append(line.split(",")[2] == "1")
    if mirror is not None:
        try:
            os.write(mirror, (line + "\n").encode())   # the same line the app gets from a real sensor run
        except OSError:
            pass                                       # the app is not reading: skip this line
    wait = start + (w + 1) * 0.1 / args.speed - time.time()
    if wait > 0:
        time.sleep(wait)
    if w % 100 == 0:
        print(f"\r{w/10:5.0f} s of {count/10:.0f} s", end="", flush=True)
ser.close()
print()

# 5. score against the answer key.
flex = np.array(flex)
edges = np.flatnonzero(np.diff(np.r_[0, key.astype(int), 0]))
trials = list(zip(edges[::2], edges[1::2]))            # (first window, window after the last)
detected = 0
delays = []
for a, b in trials:
    on = np.flatnonzero(flex[a:b])
    if len(on) > 0:
        detected += 1
        if not flex[a - 1]:                            # only time it when the flex was off before
            delays.append(on[0] / 10)
presses = np.flatnonzero(np.diff(np.r_[0, flex.astype(int)]) == 1)   # every off -> on
false = [p for p in presses if key[p] == False and p >= 20]          # in rest, after calibration
rest_seconds = (key == False).sum() / 10

print(f"detected:      {detected} of {len(trials)} movements")
if delays:
    print(f"delay:         middle {np.median(delays):.1f} s (from the answer key's start)")
print(f"false presses: {len(false)} in {rest_seconds:.0f} s of rest")
print(f"flex on:       {flex[key].mean()*100:.0f} % of the movement time, "
      f"{flex[key == False].mean()*100:.0f} % of the rest time")
