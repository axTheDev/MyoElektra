"""Signal stages for MyoArm3D - the SAME envelope the Teensy sketch makes
(sensor-lab/sketch/sensor_read, window()):
  p2p = highest - lowest sample over a 100 ms window (10 Hz envelope) -> / rest floor.
No rectify step: highest minus lowest does not care which way the signal swings.
The app shows two things per channel: the raw waveform and this p2p envelope.
(Until 2026-11-28 this was mean-|x| over 50 ms blocks, 20 Hz.)

One difference from the board: DB3 is sampled at 2 kHz and all samples are used,
so a window is 200 samples here and 100 samples (1 kHz) on the Teensy.
"""

import numpy as np

ENV_HZ = 10.0  # envelope rate -> 100 ms windows (200 samples at 2 kHz)


def envelope(raw: np.ndarray, fs: int) -> np.ndarray:
    """Peak-to-peak (max - min) of raw over non-overlapping 100 ms windows.
    raw: (samples,) or (samples, nch) -> (nblocks,) or (nblocks, nch)."""
    win = round(fs / ENV_HZ)
    n = raw.shape[0] // win
    reshaped = raw[: n * win].reshape(n, win, *raw.shape[1:])
    return reshaped.max(axis=1) - reshaped.min(axis=1)


def rest_floor(env: np.ndarray, lab: np.ndarray, win: int) -> np.ndarray:
    """Per-channel resting level of the p2p envelope: the median p2p over the
    windows that are rest from first to last sample (lab == 0). This is the
    '1.0' reference of the normalized view (1 = rest, 2.5 = the Teensy's
    flex-on threshold). The board measures its floor live; here the dataset's
    labels say where rest is.
    env: (nblocks, nch) from envelope(); lab: per-sample labels."""
    n = env.shape[0]
    rest = (lab[: n * win].reshape(n, win) == 0).all(axis=1)
    return np.median(env[rest], axis=0)
