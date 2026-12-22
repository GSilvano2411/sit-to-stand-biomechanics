"""Paths, constants and small functions shared by every step of the analysis."""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
TABLES = ROOT / "results" / "tables"
FIGURES = ROOT / "results" / "figures"
TABLES.mkdir(parents=True, exist_ok=True)
FIGURES.mkdir(parents=True, exist_ok=True)

FS = 59.97            # side video [frames/s]
FS_SCALE = 59.94      # scale video [frames/s]
PX_PER_M = 510.0      # calibration at the distance of the body
IMAGE_HEIGHT = 1080   # [px]
FC = 6.0              # cutoff frequency [Hz]
G = 9.81              # [m/s^2]
MASS = 65.6           # subject [kg], from the scale while standing still
BW = MASS * G         # body weight [N]
HAND_FORCE = 0.18     # vertical hand force in condition A, fraction of body weight (step 6)
T_EVAL = 0.15         # instant where the hand force is known [s after seat-off]

MARKERS = ["Ear", "Shoulder", "Elbow", "Wrist", "Hip", "Knee", "Ankle", "Heel", "Toe"]
SEGMENTS = ["theta_leg", "theta_thigh", "theta_trunk"]

_t = pd.read_csv(DATA / "trials.csv")
_t = _t[_t.used == 1]
TRIALS = list(_t.trial)
# EVENTS[trial] = (start, seat-off, end), 1-based frame numbers of the side video
EVENTS = {r.trial: (r.start_frame, r.seat_off_frame, r.end_frame) for r in _t.itertuples()}
CLOCK_OFFSET = dict(zip(_t.trial, _t.clock_offset_s))   # t_scale = t_side + offset


def raw_pixels(trial):
    return pd.read_csv(DATA / "mediapipe" / f"{trial}_coordinates_px.csv")


def butterworth(x, fc=FC, fs=FS):
    """Second-order low-pass Butterworth filter, forward and backward (Winter, 2009)."""
    wc = np.tan(np.pi * fc / fs) / 0.802          # 0.802 corrects the cutoff for two passes
    k1, k2 = np.sqrt(2) * wc, wc ** 2
    a0 = k2 / (1 + k1 + k2)
    a1, a2 = 2 * a0, a0
    k3 = 2 * a0 / k2
    b1, b2 = -2 * a0 + k3, 1 - 2 * a0 - k3

    def one_pass(s):
        y = s.copy()
        for n in range(2, len(s)):
            y[n] = a0 * s[n] + a1 * s[n - 1] + a2 * s[n - 2] + b1 * y[n - 1] + b2 * y[n - 2]
        return y

    p = 60                                        # reflected ends, to avoid edge effects
    padded = np.r_[2 * x[0] - x[p:0:-1], x, 2 * x[-1] - x[-2:-p - 2:-1]]
    return one_pass(one_pass(padded)[::-1])[::-1][p:-p]


def second_difference(x):
    """Acceleration by central differences (zero at both ends)."""
    return np.r_[0, (x[2:] - 2 * x[1:-1] + x[:-2]) * FS ** 2, 0]


def compare(table):
    """Mean and SD of A and B, change in % and Welch p value. The index holds the trials."""
    a, b = table[table.index.str[0] == "A"], table[table.index.str[0] == "B"]
    return pd.DataFrame({
        "A_mean": a.mean(), "A_sd": a.std(), "B_mean": b.mean(), "B_sd": b.std(),
        "change_percent": (a.mean() / b.mean() - 1) * 100,
        "p_welch": [stats.ttest_ind(a[k], b[k], equal_var=False).pvalue for k in table],
    })


def show(title, frame, digits=3):
    print(f"\n== {title}")
    print(frame.round(digits).to_string())
