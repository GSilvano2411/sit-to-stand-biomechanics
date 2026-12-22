"""Step 8. Figures of the results."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

import step1_cutoff
import step6_hand_force as s6
import step7_inverse_dynamics as s7
from common import *
from step4_polynomials import ORDER, fit, rmse

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
                     "font.size": 14, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.alpha": .25, "legend.frameon": False, "mathtext.fontset": "stix"})
NAVY, RUST, GREEN, PURPLE, GREY = "#22303D", "#A64B2A", "#1E6B34", "#5B2A86", "#7A7A7A"
COLOR = dict(A=NAVY, B=RUST)
NAME = dict(A="A: hands on table", B="B: arms crossed")
SEG_COLOR = dict(theta_leg=GREEN, theta_thigh=RUST, theta_trunk=NAVY)
SEG_NAME = dict(theta_leg="Leg", theta_thigh="Thigh", theta_trunk="Trunk")
SEAT_OFF = "time from seat-off [s]"


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIGURES / name, dpi=150)
    plt.close(fig)


def mean_band(ax, curves, t, color, label):
    """curves: one row per trial. Line: mean. Band: +/- 1 SD."""
    m, s = np.mean(curves, 0), np.std(curves, 0, ddof=1)
    ax.plot(t, m, color=color, lw=2.6, label=label)
    ax.fill_between(t, m - s, m + s, color=color, alpha=.18, lw=0)


def both(ax, data, column, t=np.linspace(-.7, 1, 103)):
    for c in "AB":
        mean_band(ax, [np.interp(t, d.Time_from_seatoff_s, d[column]) for k, d in data.groupby("Trial") if k[0] == c],
                  t, COLOR[c], NAME[c])
    ax.axvline(0, color="#777", lw=1, ls="--")
    ax.set_xlabel(SEAT_OFF)


def cutoff():
    amplitude, residual = step1_cutoff.analyse()
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.6))
    for m, c in zip(step1_cutoff.JOINTS, (NAVY, RUST, GREEN, "#8a6fb0")):
        a = np.median([np.hypot(amplitude[t, m, "x"][1:], amplitude[t, m, "y"][1:]) for t in TRIALS], 0)
        ax[0].semilogy(step1_cutoff.FREQ[1:], a, color=c, lw=2.2, label=m)
        ax[1].plot(step1_cutoff.CUTOFFS, np.median([residual[t, m, q] for t in TRIALS for q in "xy"], 0), color=c, lw=2.2)
    for a in ax:
        a.axvline(FC, color="k", ls="--", lw=1.3)
    ax[0].set(xlabel="frequency [Hz]", ylabel="amplitude [mm], log scale", xlim=(0, 30), title="Harmonic analysis (N = 128)")
    ax[1].set(xlabel="cutoff frequency tested [Hz]", ylabel="raw − filtered [mm RMS]", xlim=(1, 20), ylim=(0, 12),
              title="Residual analysis (Winter)")
    ax[0].legend()
    save(fig, "1_cutoff_frequency.png")


def filter_effect(trial="B1"):
    start, off, end = EVENTS[trial]
    y = (IMAGE_HEIGHT - raw_pixels(trial)["Hip y"].values) / PX_PER_M
    f, t, s = butterworth(y), (np.arange(len(y)) - (off - 1)) / FS, slice(start - 1, end)
    fig, ax = plt.subplots(2, 1, figsize=(7.5, 5.6), sharex=True)
    ax[0].plot(t[s], y[s], color="#e0a58f", lw=5, label="raw")
    ax[0].plot(t[s], f[s], color=NAVY, lw=1.8, label="filtered, 6 Hz")
    ax[1].plot(t[s], second_difference(y)[s], color="#d98b6f", lw=1.2, label="from raw")
    ax[1].plot(t[s], second_difference(f)[s], color=NAVY, lw=2.4, label="from filtered")
    ax[0].set(ylabel="hip height [m]", title=f"Hip, trial {trial}")
    ax[1].set(xlabel=SEAT_OFF, ylabel="acceleration [m/s²]")
    ax[0].legend()
    ax[1].legend(ncol=2, loc="lower left")
    save(fig, "2_filter.png")


def polynomials():
    fig, ax = plt.subplots(2, 2, figsize=(10.5, 7.2))
    ax, orders = ax.ravel(), range(2, 11)
    for s in SEGMENTS:
        e = [np.mean([rmse(t, s, n) for t in TRIALS]) for n in orders]
        ax[0].plot(orders, e, "o-", color=SEG_COLOR[s], label=SEG_NAME[s], lw=2)
        ax[0].plot(ORDER[s], e[ORDER[s] - 2], "o", ms=14, mfc="none", mec=SEG_COLOR[s], mew=2)
    ax[0].set(xlabel="polynomial order", ylabel="RMSE [deg]", title="Order selection (15 trials)")
    ax[0].legend()
    for a, s in zip(ax[1:], ("theta_thigh", "theta_trunk", "theta_leg")):
        for t in ("A1", "B1"):
            tau, y, p, _ = fit(t, s, ORDER[s])
            k = (np.arange(len(y)) - (EVENTS[t][1] - EVENTS[t][0])) / FS
            a.plot(k, y, color=COLOR[t[0]], lw=6, alpha=.28, label=f"{t} raw")
            a.plot(k, p(tau), color=COLOR[t[0]], lw=1.7, label=f"{t} polynomial")
        a.set(xlabel=SEAT_OFF, ylabel="θ [deg]", title=f"{SEG_NAME[s]} angle, order {ORDER[s]}")
    ax[1].legend(fontsize=11)
    save(fig, "4_polynomials.png")


def center_of_mass():
    com = pd.read_csv(TABLES / "center_of_mass.csv")
    fig, ax = plt.subplots(2, 2, figsize=(10.5, 7.4))
    a = ax[0, 0]
    for t, q in com.groupby("Trial"):
        start, off, end = EVENTS[t]
        m = q[(q.Frame >= start) & (q.Frame <= end)]
        a.plot(100 * m.COM_x_m, 100 * m.COM_y_m, color=COLOR[t[0]], lw=1.2, alpha=.75)
        k = m[m.Frame == off]
        a.plot(100 * k.COM_x_m, 100 * k.COM_y_m, "o", color=COLOR[t[0]], ms=6)
    for c in "AB":
        a.plot([], [], color=COLOR[c], label=NAME[c])
    a.plot([], [], "o", color="#777", label="seat-off")
    a.legend(fontsize=11)
    a.set(xlabel="forward of the ankle [cm]", ylabel="height above the ankle [cm]", title="Path")
    for a, k, title, unit in ((ax[0, 1], "vx", "Forward velocity", "m/s"), (ax[1, 0], "vy", "Upward velocity", "m/s"),
                              (ax[1, 1], "ay", "Vertical acceleration", "m/s²")):
        both(a, com, k)
        a.set(ylabel=unit, title=title)
        a.axhline(0, color="#999", lw=.8)
    save(fig, "5_center_of_mass.png")


def scale():
    par = np.loadtxt(TABLES / "dial_model_constants.csv", delimiter=",", skiprows=1)
    fig, ax = plt.subplots(1, 2, figsize=(12.6, 4.7))
    for t in TRIALS:
        ax[0].plot(*s6.dial(t), color=COLOR[t[0]], lw=1.2, alpha=.75)
    for c in "AB":
        ax[0].plot([], [], color=COLOR[c], label=NAME[c])
    ax[0].axhline(0, color="#555", lw=1)
    ax[0].axhline(MASS, color=GREY, lw=1, ls="--")
    ax[0].set(xlim=(-.6, 2.2), xlabel=SEAT_OFF, ylabel="dial reading [kg]", title="What the dial shows, 15 trials")
    ax[0].legend(loc="lower right")
    k, w = s6.standing_oscillation("B3")
    spring, _ = s6.fit_model(["B3"], spring=True)
    x, f = np.arange(len(k)) / FS_SCALE, np.full(len(k), w)
    ax[1].plot(x, k, color="#e0a58f", lw=7, label="real dial (B3)")
    ax[1].plot(x, s6.simulate(par, k[0], 0, f), color=NAVY, lw=2.4, label="bouncing-ball model")
    ax[1].plot(x, s6.simulate(spring, k[0], 0, f), color=GREY, ls="--", lw=1.8, label="ordinary spring")
    ax[1].set(xlabel="time, the subject already stands still [s]", ylabel="kg", ylim=(42, 86), title="Model of the dial")
    ax[1].legend(loc="upper right")
    save(fig, "6_scale.png")


def center_of_pressure():
    t = np.linspace(0, .4, 41)
    fig, ax = plt.subplots(figsize=(7.4, 4.8))
    for rigid, c, label in ((True, "#9CA2A8", "trunk as one rigid bar"), (False, NAVY, "measured trunk, head and arms")):
        q = [s7.inverse_dynamics(k, HAND_FORCE if k[0] == "A" else 0, rigid_hat=rigid) for k in TRIALS]
        mean_band(ax, [100 * np.interp(t, z["t"], z["cop"]) for z in q], t, c, label)
    pos = pd.read_csv(TABLES / "filtered_positions_6Hz.csv")
    heel, toe = (100 * np.mean([(d[f"{m}_x_m"] - d.Ankle_x_m).mean() for _, d in pos.groupby("Trial")]) for m in ("Heel", "Toe"))
    ax.axhspan(heel, toe, color="#E2F0E3", zorder=0)
    ax.text(.395, toe - 2, "foot: heel to toe", ha="right", color=GREEN, fontweight="bold")
    ax.axhline(0, color=GREY, lw=.8, ls=":")
    ax.set(xlabel=SEAT_OFF, ylabel="center of pressure from the ankle [cm]", xlim=(0, .4), ylim=(-16, 22))
    ax.legend(loc="lower right")
    save(fig, "7a_center_of_pressure.png")


def moments():
    t = np.linspace(0, .4, 41)
    fig, ax = plt.subplots(1, 3, figsize=(14.5, 4.6))
    for a, k, title in zip(ax, ("hip", "knee"), ("Hip extensor moment", "Knee extensor moment")):
        for c in "AB":
            q = [s7.inverse_dynamics(z, HAND_FORCE if c == "A" else 0) for z in TRIALS if z[0] == c]
            mean_band(a, [np.interp(t, z["t"], z[k]) / MASS for z in q], t, COLOR[c], NAME[c])
        a.axvline(T_EVAL, color="#777", ls="--", lw=1)
        a.set(xlabel=SEAT_OFF, ylabel="N·m/kg per leg", title=title, ylim=(0, 1.1))
    ax[1].legend(fontsize=12)
    mean = lambda q: q.groupby(q.index.str[0])[["hip_moment", "knee_moment"]].mean()
    with_hands, without = mean(s7.table()), mean(s7.table(0.0))
    x = np.arange(2)
    for dx, v, c, label in ((-.2, without.loc["A"] - without.loc["B"], GREEN, "posture and movement"),
                            (.2, with_hands.loc["A"] - without.loc["A"], PURPLE, "hand force")):
        ax[2].bar_label(ax[2].bar(x + dx, v, .38, color=c, label=label), fmt="%+.2f", padding=3)
    ax[2].axhline(0, color="#555", lw=.9)
    ax[2].set_xticks(x, ["Hip", "Knee"])
    ax[2].set(ylabel="N·m/kg per leg", title=f"Change from B to A at {T_EVAL} s", ylim=(-.36, .24))
    ax[2].legend(fontsize=12, loc="upper right")
    save(fig, "7b_moments.png")


def main():
    cutoff()
    filter_effect()
    fig, ax = plt.subplots(figsize=(7, 4.5))
    both(ax, pd.read_csv(TABLES / "segment_angles.csv"), "trunk_lean")
    ax.set_ylabel("trunk lean [deg]")
    ax.legend()
    save(fig, "3_trunk_lean.png")
    polynomials()
    center_of_mass()
    scale()
    center_of_pressure()
    moments()
    print("\n== Step 8. Figures written to", FIGURES.relative_to(ROOT))


if __name__ == "__main__":
    main()
