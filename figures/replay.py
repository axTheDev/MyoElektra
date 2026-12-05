#!/usr/bin/env python3
"""Software copy of the board's detection rules, run on the dataset.

The rules are the ones in sensor-lab/sketch/sensor_read/sensor_read.ino.
The readings are made the same way tools/nina_to_teensy.py makes them for the board.
This script prints every dataset number used in final_report.tex.
The last two lines it prints are not the board's rules: they compare peak-to-peak
with the average of the rectified signal (Methods section of the report).

Needs numpy and scipy. Run from the repo root:

    python figures/replay.py "Nina Dataset/s1_0/DB3_s1/S1_E1_A1.mat"

The dataset is NinaPro DB3, subject 1, exercise 1 (ninapro.hevs.ch). It is not in the repo.
"""
import sys
import numpy as np
from scipy.io import loadmat


def load(path, channel=9):
    """Dataset -> the readings the board gets. Returns counts (windows x 100), key, p2p."""
    mat = loadmat(path)
    volts = mat["emg"][::2, channel - 1]                 # 2000 readings a second -> 1000
    moving = mat["restimulus"].ravel()[::2] > 0          # the answer key: True while the hand moves
    count = len(volts) // 100                            # windows of 100 readings (0.1 s)
    volts = volts[:count * 100].reshape(count, 100)
    key = moving[:count * 100].reshape(count, 100).mean(axis=1) > 0.5
    rest_p2p = np.median(np.ptp(volts[key == False], axis=1))
    gain = 150 / rest_p2p                                # a resting window gets a p2p of about 150 counts
    counts = np.clip(2048 + volts * gain, 0, 4095).astype(int)
    p2p = counts.max(axis=1) - counts.min(axis=1)
    return counts, key, p2p


def run(p2p, press_line=2.0, press_windows=2):
    """The board's rules, one 0.1 s window at a time. Returns flex and floor per window.

    press_line and press_windows are the board's values. Other values are only used to
    show what a different press rule would do (the last lines this script prints).
    """
    calib = []
    floor = 0.0
    flexing = False
    counter = 0
    flex_now = False
    flex_out, floor_out = [], []
    for p in p2p:
        p = int(p)
        if p <= 0:                                       # the sketch skips a window whose p2p is 0
            flex_out.append(flex_now)
            floor_out.append(int(floor))
            continue

        # floor_update(): the resting level
        if len(calib) < 20:                              # calibration: middle value of the first 20 windows
            calib.append(p)
            if len(calib) == 20:
                floor = float(sorted(calib)[10])
                floor = min(max(floor, 50), 3000)
        else:
            if p < floor:
                floor += (p - floor) / 8.0               # down fast
            elif p < 2.0 * floor and not flex_now:
                floor += (p - floor) / 32.0              # up slower, only below the press line
            elif flex_now:
                floor += (p - floor) / 128.0             # up very slowly during a flex
            if floor < 50:
                floor = 50
        f = int(floor)

        # flex_decide(): press and release
        if f == 0:
            flexing = False
            counter = 0
        elif not flexing:
            counter = counter + 1 if p > press_line * f else 0   # press: above 2 x floor, 2 windows in a row
            if counter == press_windows:
                flexing = True
                counter = 0
        else:
            counter = counter + 1 if p < 1.5 * f else 0  # release: below 1.5 x floor, 3 windows in a row
            if counter == 3:
                flexing = False
                counter = 0
        flex_now = flexing
        flex_out.append(flexing)
        floor_out.append(f)
    return np.array(flex_out), np.array(floor_out)


def find_trials(key):
    """Every labelled movement as (first window, window after the last)."""
    edges = np.flatnonzero(np.diff(np.r_[0, key.astype(int), 0]))
    return list(zip(edges[::2], edges[1::2]))


def score(flex, key):
    """The same score nina_to_teensy.py prints after a run on the board."""
    trials = find_trials(key)
    detected = 0
    delays = []
    for a, b in trials:
        on = np.flatnonzero(flex[a:b])
        if len(on) > 0:
            detected += 1
            if not flex[a - 1]:                          # only time it when the flex was off before
                delays.append(on[0] / 10)
    presses = np.flatnonzero(np.diff(np.r_[0, flex.astype(int)]) == 1)
    false = [p for p in presses if key[p] == False and p >= 20]   # in rest, after calibration
    rest_seconds = (key == False).sum() / 10
    return {
        "detected": detected,
        "movements": len(trials),
        "delay_from_label": float(np.median(delays)),
        "false_presses": len(false),
        "rest_seconds": float(rest_seconds),
        "on_in_movement": float(flex[key].mean()),
        "on_in_rest": float(flex[key == False].mean()),
    }


def press_delays(counts, key, flex):
    """Seconds from the raw signal rising to the press, for every press that starts in a movement.

    Signal rise: the rectified readings, smoothed over 20 ms, above the rest mean + 3 SD.
    The rest is the 1.2 s that ends 0.3 s before the label. Gaps shorter than 50 ms are bridged.
    """
    raw = counts.reshape(-1).astype(float) - 2048
    smooth = np.convolve(np.abs(raw), np.ones(20) / 20, mode="same")
    delays = []
    for a, b in find_trials(key):
        if flex[a - 1]:
            continue                                     # button already on: no press to time
        on = np.flatnonzero(flex[a:b])
        if len(on) == 0:
            continue
        t_press = (a + on[0] + 1) * 100                  # the board decides at the END of the window
        base = smooth[max(0, a * 100 - 1500): a * 100 - 300]
        line = base.mean() + 3 * base.std()
        start = max(0, t_press - 1500)                   # look back up to 1.5 s
        above = smooth[start:t_press] > line
        i = len(above) - 1
        gap = 0
        first = i
        while i >= 0 and gap < 50:
            if above[i]:
                first = i
                gap = 0
            else:
                gap += 1
            i -= 1
        delays.append((t_press - (start + first)) / 1000)
    return np.array(delays)


def early_releases(p2p, key, flex, floors):
    """Seconds between the real release and the release with the resting level held still."""
    n = len(p2p)
    early = []
    for a, b in find_trials(key):
        on = np.flatnonzero(flex[a:b])
        if len(on) == 0:
            continue
        s = a + on[0]
        e = s
        while e < n and flex[e]:
            e += 1                                       # e = first window with the button off again
        f0 = floors[s - 2] or 1                          # resting level just before this press
        w = s
        counter = 0
        while w < n and counter < 3:                     # 3 windows in a row below 1.5 x f0
            counter = counter + 1 if p2p[w] < 1.5 * f0 else 0
            w += 1
        early.append((w - e) / 10)
    return np.array(early)


def false_press_gaps(flex, key):
    """Seconds from every false press to the start of the next labelled movement."""
    presses = np.flatnonzero(np.diff(np.r_[0, flex.astype(int)]) == 1)
    starts = np.array([a for a, b in find_trials(key)])
    gaps = []
    for p in presses:
        if key[p] == False and p >= 20:                  # the same false presses score() counts
            later = starts[starts > p]
            if len(later) > 0:
                gaps.append((later[0] - p) / 10)
    return np.array(gaps)


def movement_peaks(p2p, key, floors):
    """The highest peak-to-peak of every movement, as a multiple of the floor just before it."""
    return np.array([p2p[a:b].max() / max(floors[a - 1], 1) for a, b in find_trials(key)])


def time_above_press_line(p2p, key, floors):
    """Share of the labelled time with the signal above 2 x the floor the movement started from."""
    above = 0
    total = 0
    for a, b in find_trials(key):
        above += (p2p[a:b] > 2.0 * max(floors[a - 1], 1)).sum()
        total += b - a
    return above / total


def presses_per_movement(key, flex):
    """How many presses every movement got, and how long each first press lasted (seconds)."""
    n = len(flex)
    how_many, first = [], []
    for a, b in find_trials(key):
        new = (np.diff(np.r_[int(flex[a - 1]), flex[a:b].astype(int)]) == 1).sum()
        how_many.append(int(new) + int(flex[a - 1]))     # a press that was already on counts as one
        on = np.flatnonzero(flex[a:b])
        if len(on) > 0:
            s = a + on[0]
            e = s
            while e < n and flex[e]:
                e += 1                                   # e = first window with the button off again
            first.append((e - s) / 10)
    return np.array(how_many), np.array(first)


def compare_amplitudes(path):
    """Peak-to-peak against the average of the rectified signal, in the same 0.1 s windows.

    Not the board's rules. All 12 electrodes, at the dataset's 2000 readings a second, with a
    fixed resting level for each electrode: the middle value of its rest windows.
    The level of a movement is the middle value of its windows, on the electrode where that is highest.
    Returns, for both: (name, movements with a level of 2.5 or more, share of rest windows above 2.5).
    """
    mat = loadmat(path)
    emg = mat["emg"]
    moving = mat["restimulus"].ravel() > 0
    edges = np.flatnonzero(np.diff(np.r_[0, moving.astype(int), 0]))
    trials = list(zip(edges[::2], edges[1::2] - 1))      # first and last labelled reading of every movement
    count = len(emg) // 200                              # windows of 200 readings (0.1 s)
    windows = emg[:count * 200].reshape(count, 200, -1)
    rest = moving[:count * 200].reshape(count, 200).any(axis=1) == False
    out = []
    for name, amplitude in [("peak-to-peak", windows.max(axis=1) - windows.min(axis=1)),
                            ("rectified average", np.abs(windows).mean(axis=1))]:
        level = amplitude / np.median(amplitude[rest], axis=0)
        loudest = np.array([np.median(level[a // 200: b // 200 + 1], axis=0).max() for a, b in trials])
        out.append((name, int((loudest >= 2.5).sum()), float((level[rest] > 2.5).mean())))
    return out


if __name__ == "__main__":
    path = sys.argv[1]
    channel = int(sys.argv[2]) if len(sys.argv) > 2 else 9
    counts, key, p2p = load(path, channel)
    flex, floors = run(p2p)
    trials = find_trials(key)
    s = score(flex, key)
    print(f"channel {channel}, {len(p2p) / 10:.0f} s")
    print(f"detected:        {s['detected']} of {s['movements']} movements")
    print(f"delay:           middle {s['delay_from_label']:.1f} s from the label's start")
    gaps = false_press_gaps(flex, key)
    print(f"false presses:   {s['false_presses']} in {s['rest_seconds']:.0f} s of rest "
          f"({s['false_presses'] / s['rest_seconds'] * 60:.2f} a minute), "
          f"{(gaps <= 1.1).sum()} of them within 1.1 s before a labelled movement")
    print(f"flex on:         {s['on_in_movement'] * 100:.0f} % of the movement time, "
          f"{s['on_in_rest'] * 100:.0f} % of the rest time")
    print(f"signal:          above 2 x the floor the movement started from for "
          f"{time_above_press_line(p2p, key, floors) * 100:.0f} % of the movement time")
    d = press_delays(counts, key, flex)
    print(f"signal to press: middle {np.median(d):.2f} s over {len(d)} presses, "
          f"quarter points {np.percentile(d, 25):.2f} and {np.percentile(d, 75):.2f} s, "
          f"{(d <= 0.3).mean() * 100:.0f} % within 0.3 s, {(d <= 0.5).mean() * 100:.0f} % within 0.5 s")
    e = early_releases(p2p, key, flex, floors)
    print(f"early release:   middle {np.median(e):.1f} s, {(e > 0.3).sum()} of {len(e)} more than 0.3 s early, "
          f"{(e > 1.0).sum()} more than 1 s early, biggest {e.max():.1f} s")
    how_many, first = presses_per_movement(key, flex)
    print(f"presses:         {(how_many > 1).sum()} movements with more than one press, "
          f"first press of a movement middle {np.median(first):.1f} s")
    peaks = movement_peaks(p2p, key, floors)
    print(f"peak:            middle {np.median(peaks):.1f} x the floor the movement started from")
    missed = [(i + 1, float(a / 10)) for i, (a, b) in enumerate(trials) if not flex[a:b].any()]
    print(f"missed:          {missed}  (movement number in the file, start in seconds)")
    labels = loadmat(path)["restimulus"].ravel()[::2]    # which of the exercise's 17 movements, per reading
    for number, start in missed:
        a, b = trials[number - 1]
        over = np.flatnonzero(p2p[a:b] > 2.0 * floors[a:b])
        print(f"  number {number}:     movement {int(labels[(a + b) // 2 * 100])} of the exercise, "
              f"peak {peaks[number - 1]:.1f} x the floor it started from, {len(over)} windows above the press line, "
              f"{'some' if np.any(np.diff(over) == 1) else 'none'} of them two in a row")
    print("other press rules (not on the board):")
    for name, kw in [("1 window above 2 x", {"press_windows": 1}), ("3 windows above 2 x", {"press_windows": 3}),
                     ("2 windows above 2.5 x", {"press_line": 2.5})]:
        other = run(p2p, **kw)[0]
        v = score(other, key)
        dv = press_delays(counts, key, other)
        print(f"  {name:22s} detected {v['detected']} of {v['movements']} "
              f"({v['detected'] / v['movements'] * 100:.0f} %), {v['false_presses']} false presses "
              f"({v['false_presses'] / v['rest_seconds'] * 60:.2f} a minute), "
              f"signal to press middle {np.median(dv) * 1000:.0f} ms")
    print("peak-to-peak against the average of the rectified signal (not the board's rules):")
    for name, movements, rest_share in compare_amplitudes(path):
        print(f"  {name:22s} {movements} of {s['movements']} movements at 2.5 x rest or more, "
              f"{rest_share * 100:.1f} % of the rest windows above 2.5 x")
