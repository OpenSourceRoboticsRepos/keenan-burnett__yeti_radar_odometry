#!/usr/bin/env python3
"""Summarize localization_accuracy.csv as in the paper's Table II.

Median translation and rotation error of each estimator with respect to the
ground truth, computed as in scripts/get_localization_accuracy.py (which reads a
hard-coded file name and also plots). Prints "[demo] RESULT: PASS" when every
ground-truth pair was processed and compensating for motion distortion and
Doppler effects reduces the median translation error compared to rigid RANSAC.
"""
import sys

import numpy as np

# Paper, Table II: (translation error m, rotation error deg)
PAPER = {"RIGID": (2.2976, 0.7110), "MC": (1.3403, 1.0766), "MC+DOPP": (0.4327, 0.9984)}
# Column offsets in localization_accuracy.csv (see src/localization.cpp):
# T1 rigid, T2 Doppler only, T3 Doppler then MD, T4 MD only, T5 MD then Doppler.
METHODS = [("RIGID", 0), ("DOPP ONLY", 3), ("MC+DOPP", 6), ("MC", 9), ("MC then DOPP", 12)]


def yaw_diff(a, b):
    d = np.arctan2(np.sin(a - b), np.cos(a - b))
    return np.abs(d)


def main():
    acc = np.loadtxt(sys.argv[1], delimiter=",", ndmin=2)
    with open(sys.argv[2]) as f:
        n_gt = sum(1 for line in f if line.strip()) - 1
    gtx, gty, gtyaw = acc[:, 15], acc[:, 16], acc[:, 17]
    print("[demo] pairs processed: %d / %d" % (len(acc), n_gt))
    print("[demo] %-14s %12s %12s   %s" % ("method", "med dt (m)", "med dr (deg)", "paper (m, deg)"))
    med = {}
    for name, c in METHODS:
        dt = np.hypot(gtx - acc[:, c], gty - acc[:, c + 1])
        dr = np.degrees(yaw_diff(gtyaw, acc[:, c + 2]))
        med[name] = np.median(dt)
        ref = PAPER.get(name)
        ref_s = "%.4f, %.4f" % ref if ref else "-"
        print("[demo] %-14s %12.4f %12.4f   %s" % (name, np.median(dt), np.median(dr), ref_s))
    red_mc = 100 * (1 - med["MC"] / med["RIGID"])
    red_all = 100 * (1 - med["MC+DOPP"] / med["RIGID"])
    print("[demo] translation error reduction vs rigid: MC %.1f %% (paper 41.7 %%), "
          "MC+Doppler %.1f %% (paper 81.2 %%)" % (red_mc, red_all))
    ok = len(acc) == n_gt and med["MC+DOPP"] < med["RIGID"]
    print("[demo] RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
