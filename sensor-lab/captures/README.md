# captures/ — kept experiments, one line per P2P envelope window (10 Hz unless noted)

## 2026-11-09_rest_floor480_17s.csv
Session 1, dry pads, inner forearm. 171 windows (~17 s at 10 Hz), fully relaxed.
Median floor ≈ 479 counts (IQR 469–489). Basis for "1–2 s calibration suffices".

## 2026-11-09_clenches_floor185_halfstream.csv
Session 2 (better contact). 64 windows (~6.4 s of coverage) — HALF-STREAMED: a second
`cat` was reading the port concurrently, so every other window survives. Each line is
still a complete 100 ms window. Rest floor ≈ 185, two clean clench hills peaking 826/860
(~4.5× floor, no clipping). Basis for "absolute thresholds dead" + first real clench number.

## Not kept but recorded in PIPELINE.md rules
- raw 1 kHz capture (~10.6k lines): baseline raw ≈ 1855 counts, rest sd ~280–330.
- session-1 "clench = 3708 pinned": suspected mechanical squeeze artifact, open issue.

Rule of the folder: name files `date_what_sensorstate_duration.csv`, write the story
HERE, not only in the filename. Check `fuser /dev/ttyACM0` before capturing.

## 2026-11-23_capture_34s

Bench record: serial, 10.0 Hz, lanes ['env', 'floor', 'flex'], 340 lines, 34 s. Note: (none). Marks: 0.
Eight clenches, recorded with the floor rule of that day: the floor moved 1/64 of the way in both
directions, below 2 x floor. The floor stayed near 1000 while the real rest was near 600, and it climbed
during a held clench, so 4 of the 8 clenches were missed. The present floor rule was written on this
recording; replaying the file with it finds 8 of 8 (see the comment in floor_update() in the sketch).
Skin prep and posture were not written down.

## 2026-12-01_gel_forearm_fists_49s

Gel electrodes on the SparkFun CAB-12970 cable, forearm, fist clenches, CarX running. 490 windows (49 s),
cut from a 961 s bench session (lines 6146 to 6635 of the app's session log). Sketch of that day:
flex on above 2 x floor, floor rises 1/32 below 2 x and 1/128 during a flex.
Matches the phone video IMG_9958.MOV (the video starts 2 s into this file; matched by the pattern of the
fists, the phone clock was about 2 minutes off). 7 fists in the video, 7 detected, one extra press at the
start while the arm was moved into place. The floor climbs from about 190 to 930 during the run.
