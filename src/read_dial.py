"""Read the analog scale from its video (optional: it needs the *_Scale.mp4 videos).

The red line of the scale is fixed and the disc turns 3 degrees per kg (120 kg per turn).
For each frame, the visible part of the dial is unrolled into a strip (perspective model
fitted to the 1 kg marks) and compared with a map of the whole dial, for every angle and
several amounts of motion blur. The best path in time is found by dynamic programming, with
a penalty for sudden changes of the disc speed, so a fast turn is not read as a slow one.

    python src/read_dial.py path/to/videos          # all the trials
    python src/read_dial.py path/to/videos B1 A3    # only some

Writes results/tables/scale_dial_readings_new.csv. The readings used in the analysis are in
data/scale_dial_readings.csv. This reader only works for our scale and our camera position.
"""
import sys

import cv2

from common import *

STEP, NT = 0.5, 720                 # angular step [deg], steps per turn
# r, theta -> pixel, fitted to the 1 kg marks (rms error below 2 px)
H = [290.03267358316225, -4.428938958691055, 220.8100232675425, -3.629376160981941,
     291.1096142296162, 692.7496628631538, -0.006512131301335086, -0.005547849442205424]
BLUR = [1, 5, 9, 13, 19, 25, 31, 39]          # motion blur [steps]
VMAX, AMAX, ACC_PENALTY = 70, 16, .0012       # speed and acceleration limits [steps/frame]

ANGLES = np.arange(-54, 54.01, STEP)
RADII = np.linspace(.60, 1.14, 44)


def project(r, th):
    x, y = r * np.sin(th), -r * np.cos(th)
    d = 1 + H[6] * x + H[7] * y
    return (H[0] * x + H[1] * y + H[2]) / d, (H[3] * x + H[4] * y + H[5]) / d


_r, _t = np.meshgrid(RADII, np.radians(ANGLES), indexing="ij")
_x, _y = project(_r, _t)
MAP_X, MAP_Y = np.float32(_x), np.float32(_y - 340)
MASK = (MAP_X > 4) & (MAP_X < 459) & (MAP_Y > 3) & (MAP_Y < 305) & ((MAP_X < 216) | (MAP_X > 243))
MASK_F = MASK.astype(np.float32)
COLUMN = np.round(ANGLES / STEP).astype(int)


def load(path):
    cap, frames = cv2.VideoCapture(str(path)), []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)[340:720])
    if not frames:
        sys.exit(f"Cannot read {path}")
    return np.array(frames)


def template_bank():
    z = np.load(DATA / "dial_template.npz")
    weight = (z["W"] > 0).astype(float)
    t = z["T"] / np.maximum(z["W"], 1)
    t = (t - (t * weight).sum(1, keepdims=True) / weight.sum(1, keepdims=True)) * weight
    strips, masks = [], []
    for b in BLUR:
        k = np.ones(b) / b
        smooth = lambda a: np.array([np.convolve(np.r_[r[-60:], r, r[:60]], k, "same")[60:-60] for r in a])
        wb = smooth(weight)
        tb = smooth(t) / np.maximum(wb, .05)
        for q in range(NT):
            c = (COLUMN + q) % NT
            w = MASK & (wb[:, c] > .6)
            strips.append((tb[:, c] * w)[::2, ::2].ravel().astype(np.float32))
            masks.append(w[::2, ::2].ravel())
    return np.array(strips), np.array(masks, np.float32)


def scores(frames, i0, i1, bank, masks, reference):
    """Similarity of each frame with every angle and every blur."""
    rest = np.median(frames[60:90], 0).astype(np.float32)
    _, warp = cv2.findTransformECC(reference, rest, np.float32([[1, 0, 0], [0, 1, 0]]), cv2.MOTION_AFFINE,
                                   (3, 200, 1e-6), None, 5)
    f = [cv2.warpAffine(g, warp, (464, 380), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP) for g in frames[i0:i1]]
    u = np.log(np.array([cv2.remap(cv2.GaussianBlur(g, (3, 3), 0), MAP_X, MAP_Y, 1) for g in f], np.float32) + 8)
    moving = np.r_[0, np.abs(np.diff(u, axis=0)).mean((1, 2))]
    background = np.median(u[moving > np.percentile(moving, 60)], 0)      # light and reflections
    h = []
    for s in u:
        v = s - background
        mean = cv2.blur(v * MASK_F, (121, 45)) / np.maximum(cv2.blur(MASK_F, (121, 45)), 1e-3)
        h.append(((v - mean) * MASK_F)[::2, ::2].ravel())
    h = np.array(h, np.float32)
    s = (h @ bank.T) / np.sqrt((bank ** 2).sum(1) * (h ** 2 @ masks.T) + 1e-4)
    covered = masks.sum(1) / masks.sum(1).max()
    return np.where(covered > .35, s, -.2).reshape(len(h), len(BLUR), NT)


def best_path(s):
    """Dynamic programming over angle and speed. Returns kg and the similarity."""
    n, s = len(s), s.astype(np.float32)
    speeds, blur = np.arange(-VMAX, VMAX + 1), np.array(BLUR)
    acc = np.arange(-AMAX, AMAX + 1)
    penalty = ACC_PENALTY * acc.astype(np.float32) ** 2
    # blur levels that are possible for each speed
    allowed = [[j for j in range(len(blur)) if blur[j] <= max(1., 1.15 * abs(v)) + 4
                and blur[j] >= min(.35 * abs(v), 25)] for v in speeds]
    groups = {}
    for i, a in enumerate(allowed):
        groups.setdefault(tuple(a), []).append(i)
    cost = np.full((len(speeds), NT), -1e6, np.float32)
    cost[VMAX] = s[0].max(0)
    back = np.zeros((n, len(speeds), NT), np.int8)
    index, row = (np.arange(NT)[None, :] - speeds[:, None]) % NT, np.arange(len(speeds))[:, None]
    for t in range(1, n):
        best, arg = np.full_like(cost, -1e9), np.zeros(cost.shape, np.int8)
        for a, p in zip(acc, penalty):
            c = np.full_like(cost, -1e9)
            if a >= 0:
                c[a:] = cost[:len(speeds) - a] - p
            else:
                c[:a] = cost[-a:] - p
            better = c > best
            best[better], arg[better] = c[better], a
        back[t] = arg[row, index]
        gain = np.empty_like(cost)
        for a, i in groups.items():
            gain[i] = s[t][list(a)].max(0)
        cost = best[row, index] + gain
        cost -= cost.max()
    v, f = np.unravel_index(cost.argmax(), cost.shape)
    speed, angle = np.zeros(n, int), np.zeros(n, int)
    for t in range(n - 1, -1, -1):
        speed[t], angle[t] = speeds[v], f
        if t:
            a = back[t, v, f]
            f, v = (f - speeds[v]) % NT, v - a
    first = angle[0] if angle[0] < NT * .8 else angle[0] - NT
    total = first + np.r_[0, np.cumsum(speed[1:])]
    return total * STEP / 3, np.array([s[t][:, angle[t]].max() for t in range(n)])


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    folder, trials = Path(sys.argv[1]), sys.argv[2:] or TRIALS
    bank, masks = template_bank()
    reference = np.median(load(folder / "B1_Scale.mp4")[300:320], 0).astype(np.float32)
    rows = []
    for t in trials:
        to_scale = lambda frame: int(((frame - 1) / FS + CLOCK_OFFSET[t]) * FS_SCALE)
        frames = load(folder / f"{t}_Scale.mp4")
        i0, i1 = max(30, to_scale(EVENTS[t][0]) - 250), to_scale(EVENTS[t][2]) + 165
        kg, quality = best_path(scores(frames, i0, i1, bank, masks, reference))
        kg = kg - np.median(kg[:20])                       # zero with nobody pushing on the scale
        i = np.arange(i0, i0 + len(kg))
        side = i / FS_SCALE - CLOCK_OFFSET[t]
        rows.append(pd.DataFrame(dict(Trial=t, Frame_scale=i + 1, Time_side_s=side.round(4),
                                      Frame_side=(side * FS + 1).round(2), kg=kg.round(2), Match_quality=quality.round(2))))
        print(t, "highest %.1f kg, lowest %.1f kg, final %.1f kg" % (kg.max(), kg.min(), np.median(kg[-20:])), flush=True)
    pd.concat(rows).to_csv(TABLES / "scale_dial_readings_new.csv", index=False)


if __name__ == "__main__":
    main()
