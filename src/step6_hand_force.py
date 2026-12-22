"""Step 6. Vertical hand force in condition A.

The analog scale is under the feet, so
    hands = total vertical force (video) - force on the feet (scale).
The disc of the scale overshoots, so its reading is first corrected with a model.
"""
from scipy.optimize import least_squares

from common import *

DT = 1 / FS_SCALE
_dial = pd.read_csv(DATA / "scale_dial_readings.csv")


def dial(trial):
    """Time from seat-off [s] and dial reading [kg]."""
    d = _dial[_dial.Trial == trial]
    t = (d.Frame_scale.values - 1) / FS_SCALE - CLOCK_OFFSET[trial] - (EVENTS[trial][1] - 1) / FS
    return t, d.kg.values


def simulate(par, x0, v0, force, substeps=20):
    """Dial reading x [kg] driven by the true force on the feet [kg].

    Below the force the disc 'falls' with an almost constant acceleration; above it, it
    meets a stiff stop and bounces. Equal constants on both sides give an ordinary spring.
    """
    g0, kl, cl, kh, ch = par
    x, v, out, h = x0, v0, [x0], DT / substeps
    for i in range(len(force) - 1):
        for j in range(substeps):
            gap = force[i] + (force[i + 1] - force[i]) * j / substeps - x
            a = g0 * np.tanh(gap) + kl * gap - cl * v if gap > 0 else kh * gap - ch * v
            v += a * h
            x += v * h
        out.append(x)
    return np.array(out)


def standing_oscillation(trial, n=75):
    """The dial while the subject already stands still: the true force is the body weight."""
    t, k = dial(trial)
    local_max = k == np.array([k[max(0, i - 6):i + 7].max() for i in range(len(k))])
    peak = np.flatnonzero((t > .7) & (t < 1.6) & local_max)[0]
    return k[peak:peak + n], np.median(k[-20:])


def fit_model(trials, spring=False):
    data = [standing_oscillation(t) for t in trials]

    def expand(p):
        return [0, p[0], p[1], p[0], p[1]] if spring else np.abs(p)

    def error(p):
        return np.concatenate([simulate(expand(p), k[0], 0, np.full(len(k), w), 8) - k for k, w in data])

    starts = [[150, 3]] if spring else [[800, 5, 1, 900, 5], [1200, 1, 2, 2500, 10], [400, 20, 2, 500, 5]]
    scale = [100, 3] if spring else [500, 10, 3, 1000, 10]
    best = min((least_squares(error, p, x_scale=scale, diff_step=1e-2) for p in starts), key=lambda s: s.cost)
    return expand(best.x), np.sqrt(np.mean(best.fun ** 2))


def force_at_first_peak(trial, par):
    """Force on the feet that makes the model follow the 12 readings around the first peak."""
    t, k = dial(trial)
    j = np.flatnonzero((t > 0) & (t < .35))
    peak = j[k[j].argmax()]
    w = np.arange(peak - 5, peak + 7)

    def error(p):
        return simulate(par, p[0], p[1], p[2] + p[3] * (np.arange(12) - 5) * DT, 10) - k[w]

    best = min((least_squares(error, [k[w[0]], 250, f0, -50], x_scale=[1, 50, 5, 200], diff_step=1e-3)
                for f0 in (k[peak] - 15, k[peak] - 5, k[peak])), key=lambda s: s.cost)
    return t[peak], k[peak], best.x[2]


def total_force(trial, at, com):
    """M (g + a) of the center of mass, in kg. The height is smoothed again at 4 Hz."""
    c = com[com.Trial == trial]
    return np.interp(at, c.Time_from_seatoff_s, MASS * (1 + second_difference(butterworth(c.COM_y_m.values, 4)) / G))


def main():
    com = pd.read_csv(TABLES / "center_of_mass.csv")
    par, err = fit_model(TRIALS)
    _, err_spring = fit_model(TRIALS, spring=True)
    print("\n== Step 6. Hand force")
    print("Dial model constants:", np.round(par, 2), "| RMS error %.1f kg (ordinary spring %.1f kg)" % (err, err_spring))
    np.savetxt(TABLES / "dial_model_constants.csv", [par], delimiter=",", header="g0,kl,cl,kh,ch", comments="")
    rows = {}
    for t in TRIALS:
        at, reading, feet = force_at_first_peak(t, par)
        rows[t] = dict(peak_time_s=at, dial_peak_kg=reading, feet_kg=feet, total_kg=total_force(t, at, com))
    r = pd.DataFrame(rows).T
    r["difference_kg"] = r.total_kg - r.feet_kg
    r.rename_axis("Trial").round(3).to_csv(TABLES / "hand_force.csv")
    result = compare(r)
    print(result.round(3).to_string())
    a, b = (r.difference_kg[r.index.str[0] == c] for c in "AB")
    va, vb = a.var() / len(a), b.var() / len(b)
    dof = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    hands, half = a.mean() - b.mean(), stats.t.ppf(.975, dof) * np.sqrt(va + vb)
    print("Hands = %.1f - %.1f = %.1f kg (95%% interval %.1f to %.1f), %.0f%% of body weight"
          % (a.mean(), b.mean(), hands, hands - half, hands + half, 100 * hands / MASS))
    return result


if __name__ == "__main__":
    main()
