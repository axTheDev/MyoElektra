#!/usr/bin/env python3
"""Draws the three data figures of final_report.tex into this folder.

    fig_detection.pdf   raw readings and peak-to-peak of one dataset movement
    fig_dataset.pdf     the missed movement, and the delay from signal rise to press
    fig_arm.pdf         the forearm run (sensor-lab/captures/2026-12-01_gel_forearm_fists_49s)

Needs numpy, scipy and matplotlib. Run from the repo root:

    python figures/make_figures.py "Nina Dataset/s1_0/DB3_s1/S1_E1_A1.mat"

(fig_parts.jpg is a photo with labels drawn on it; it is not made by this script.)
"""
import os
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)      # replay.py sits next to this script
import replay

REPO = os.path.dirname(HERE)
ARM = os.path.join(REPO, "sensor-lab", "captures", "2026-12-01_gel_forearm_fists_49s", "recorded.csv")

DARK, GREY, BLUE = "#222222", "#8A8A8A", "#1A5FA0"
plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Nimbus Roman", "Liberation Serif", "DejaVu Serif"],
    "font.size": 8, "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "axes.spines.top": False, "axes.spines.right": False,
    "pdf.fonttype": 42,
})
WIDTH = 3.45   # one IEEE column, in inches


def shade(ax, t, on, **kw):
    """Colour the stretches where on is True. t = left edge of every window, in seconds."""
    edges = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
    for a, b in zip(edges[::2], edges[1::2]):
        ax.axvspan(t[0] + a / 10, t[0] + b / 10, lw=0, **kw)


def save(fig, name):
    fig.savefig(os.path.join(HERE, name + ".pdf"))
    if len(sys.argv) > 2:                                 # optional: a folder for PNG copies to look at
        fig.savefig(os.path.join(sys.argv[2], name + ".png"), dpi=300)
    plt.close(fig)


counts, key, p2p = replay.load(sys.argv[1])
flex, floors = replay.run(p2p)
trials = replay.find_trials(key)

# ---------- fig_detection: one fist (movement 6, repetition 1) ----------
w0, w1 = 2715, 2765                                       # windows = 271.5 s to 276.5 s
raw = counts[w0:w1].reshape(-1)
t_raw = np.arange(len(raw)) / 1000
t_win = np.arange(w1 - w0) / 10
fig, (a1, a2) = plt.subplots(2, 1, figsize=(WIDTH, 2.75), sharex=True, gridspec_kw={"height_ratios": [1, 1.25]})
a1.plot(t_raw, raw, color=DARK, lw=0.35)
a1.set_ylabel("Raw (counts)")
a1.set_title("(a) raw readings, 1000 per second", loc="left", fontsize=8, pad=3)
shade(a2, t_win, flex[w0:w1], color=BLUE, alpha=0.15)
a2.plot(t_win + 0.05, p2p[w0:w1], color=DARK, lw=0.9, marker="o", ms=1.8, label="peak-to-peak")
a2.plot(t_win + 0.05, floors[w0:w1], color=GREY, lw=0.9, label="floor (resting level)")
a2.plot(t_win + 0.05, 2.0 * floors[w0:w1], color=GREY, lw=0.9, ls="--", label=r"press line, 2$\times$ floor")
a2.plot(t_win + 0.05, 1.5 * floors[w0:w1], color=GREY, lw=0.9, ls=":", label=r"release line, 1.5$\times$ floor")
a2.set_ylim(0, 3100)
a2.set_ylabel("Peak-to-peak (counts)")
a2.set_xlabel("Time (s)")
a2.set_title("(b) one value per 0.1 s window; shaded = button pressed", loc="left", fontsize=8, pad=3)
a2.legend(frameon=False, loc="upper left", ncol=2, handlelength=1.8, columnspacing=1.0, borderaxespad=0.1, labelspacing=0.25)
a2.set_xlim(0, 5)
fig.tight_layout(pad=0.3, h_pad=0.6)
save(fig, "fig_detection")
on = np.flatnonzero(np.diff(np.r_[0, flex[w0:w1].astype(int), 0])) / 10
print("fig_detection: presses at", on, "| p2p peak", p2p[w0:w1].max(), "| floor", floors[w0], "to", floors[w1 - 1])

# ---------- fig_dataset: the missed movement, and the delay ----------
missed = [i for i, (a, b) in enumerate(trials) if not flex[a:b].any()][0]
w0 = trials[missed - 1][0] - 25
w1 = trials[missed + 1][1] + 15
t = np.arange(w0, w1) / 10
fig, (a1, a2) = plt.subplots(2, 1, figsize=(WIDTH, 3.1), gridspec_kw={"height_ratios": [1.25, 1]})
shade(a1, t, flex[w0:w1], color=BLUE, alpha=0.15, ymax=0.72)
shade(a1, t, key[w0:w1], color=DARK, ymin=0.93, ymax=0.98)
a1.plot(t + 0.05, p2p[w0:w1], color=DARK, lw=0.7, label="peak-to-peak")
a1.plot(t + 0.05, 2.0 * floors[w0:w1], color=GREY, lw=0.9, ls="--", label=r"press line, 2$\times$ floor")
a1.plot(t + 0.05, floors[w0:w1], color=GREY, lw=0.9, label="floor")
a1.set_xlim(t[0], t[-1] + 0.1)
a1.set_ylim(0, 1500)
a1.set_ylabel("Peak-to-peak (counts)")
a1.set_xlabel("Time in the recording (s)")
a1.set_title("(a) black bar = labelled movement; shaded = button pressed", loc="left", fontsize=8, pad=3)
am, bm = trials[missed]
a1.annotate("missed", xy=((am + bm) / 20, p2p[am:bm].max() * 1.02), xytext=((am + bm) / 20, 760),
            ha="center", fontsize=7, arrowprops={"arrowstyle": "-", "lw": 0.5, "color": DARK})
a1.legend(frameon=False, loc="upper left", ncol=3, handlelength=1.6, columnspacing=1.0, borderaxespad=0.1, bbox_to_anchor=(0, 0.91))
d = replay.press_delays(counts, key, flex)
a2.hist(d, bins=np.arange(0, 1.55, 0.05), color=DARK, rwidth=0.85)
a2.axvline(np.median(d), color=BLUE, lw=1.0, label="middle value, %.2f s" % np.median(d))
a2.axvline(0.1, color=GREY, lw=0.9, ls="--", label="target, 0.1 s")
a2.legend(frameon=False, loc="upper right", handlelength=1.8, borderaxespad=0.1)
a2.set_xlim(0, 1.5)
a2.set_xlabel("Time from signal rise to press (s)")
a2.set_ylabel("Presses")
a2.set_title("(b) %d presses" % len(d), loc="left", fontsize=8, pad=3)
fig.tight_layout(pad=0.3, h_pad=0.8)
save(fig, "fig_dataset")
print("fig_dataset: windows", w0, w1, "| missed movement", missed + 1, "at", am / 10, "s | delays", len(d), "longest", d.max())

# ---------- fig_arm: the forearm run ----------
rows = np.array([[int(x) for x in line.split(",")] for line in open(ARM) if line[0].isdigit()])
env, floor, fx = rows[:, 0], rows[:, 1], rows[:, 2] == 1
t = np.arange(len(env)) / 10
fig, ax = plt.subplots(figsize=(WIDTH, 1.9))
shade(ax, t, fx, color=BLUE, alpha=0.15)
ax.plot(t + 0.05, env, color=DARK, lw=0.7, label="peak-to-peak")
ax.plot(t + 0.05, 2.0 * floor, color=GREY, lw=0.9, ls="--", label=r"press line, 2$\times$ floor")
ax.plot(t + 0.05, floor, color=GREY, lw=0.9, label="floor")
ax.set_xlim(0, t[-1] + 0.1)
ax.set_ylim(0, 4400)
ax.set_xlabel("Time (s)")
ax.set_ylabel("Peak-to-peak (counts)")
ax.legend(frameon=False, loc="upper left", ncol=3, handlelength=1.6, columnspacing=1.0, borderaxespad=0.1)
fig.tight_layout(pad=0.3)
save(fig, "fig_arm")
edges = np.flatnonzero(np.diff(np.r_[0, fx.astype(int), 0]))
print("fig_arm:", len(env), "windows | presses:", [(a / 10, b / 10) for a, b in zip(edges[::2], edges[1::2])], "| floor", floor[0], "to", floor[-1], "| max", env.max())
