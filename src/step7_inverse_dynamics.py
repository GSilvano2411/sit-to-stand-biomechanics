"""Step 7. Joint forces and moments: 3 segments, from the trunk down to the ankle.

Kinematics come from the fitted polynomials. Moments are given per leg; positive means
extensor (hip, knee) or plantarflexor (ankle). Valid only after seat-off.
"""
from common import *
from step4_polynomials import ORDER, fit

_pos = None
M_LEG, M_THIGH, M_HAT, M_FEET = .093 * MASS, .2 * MASS, .678 * MASS, .029 * MASS   # both sides


def cross(r, f):
    return r[0] * f[1] - r[1] * f[0]


def inverse_dynamics(trial, hand_force, rigid_hat=False, hand_offset=0.0):
    """hand_force: vertical, fraction of body weight. hand_offset: metres ahead of the wrist.

    rigid_hat=True puts the center of mass of head, arms and trunk at a fixed point of the trunk.
    """
    global _pos
    if _pos is None:
        _pos = pd.read_csv(TABLES / "filtered_positions_6Hz.csv")
    start, off, end = EVENTS[trial]
    d = _pos[(_pos.Trial == trial) & (_pos.Frame >= start) & (_pos.Frame <= end)]
    P = {m: np.array([d[f"{m}_x_m"].values, d[f"{m}_y_m"].values]) for m in MARKERS}
    length = lambda a, b: np.hypot(*(P[a] - P[b])).mean()
    L_leg, L_thigh, L_trunk = length("Ankle", "Knee"), length("Knee", "Hip"), length("Hip", "Shoulder")

    th = {}
    for s in SEGMENTS:
        tau, _, p, T = fit(trial, s, ORDER[s])
        th[s] = [np.radians(v) for v in (p(tau), p.deriv(1)(tau) / T, p.deriv(2)(tau) / T ** 2)]
    unit = lambda s: np.array([np.cos(th[s][0]), np.sin(th[s][0])])
    unit_acc = lambda s: (th[s][2] * np.array([-np.sin(th[s][0]), np.cos(th[s][0])]) - th[s][1] ** 2 * unit(s))
    leg, thigh, trunk = SEGMENTS

    # positions and accelerations, chained from the fixed ankle
    ankle = P["Ankle"].mean(1)[:, None]
    knee, a_knee = ankle + L_leg * unit(leg), L_leg * unit_acc(leg)
    hip, a_hip = knee + L_thigh * unit(thigh), a_knee + L_thigh * unit_acc(thigh)
    c_leg, a_leg = ankle + .567 * L_leg * unit(leg), .567 * L_leg * unit_acc(leg)
    c_thigh, a_thigh = knee + .567 * L_thigh * unit(thigh), a_knee + .567 * L_thigh * unit_acc(thigh)
    c_hat, a_hat = hip + .374 * L_trunk * unit(trunk), a_hip + .374 * L_trunk * unit_acc(trunk)
    if not rigid_hat:       # the head and the arms move: take their mass from the measured points
        measured = (.497 * (P["Shoulder"] + P["Hip"]) / 2 + .081 * P["Ear"]
                    + .056 * (.564 * P["Shoulder"] + .436 * P["Elbow"])
                    + .044 * (.318 * P["Elbow"] + .682 * P["Wrist"])) / .678
        c_hat = hip + measured - P["Hip"]

    inertia = lambda m, L, rho: m * (rho * L) ** 2
    g = np.array([[0], [-G]])
    n = len(d)
    F_hands = np.vstack([np.zeros(n), np.full(n, hand_force * BW)])
    hand = P["Wrist"] + np.array([[hand_offset], [0]])

    # Newton-Euler, one segment at a time: sum F = m a, sum M = I alpha
    F_hip = M_HAT * (a_hat - g) - F_hands
    M_hip = inertia(M_HAT, L_trunk, .496) * th[trunk][2] - cross(hip - c_hat, F_hip) - cross(hand - c_hat, F_hands)
    F_knee = M_THIGH * (a_thigh - g) + F_hip
    M_knee = (inertia(M_THIGH, L_thigh, .323) * th[thigh][2] + M_hip
              - cross(knee - c_thigh, F_knee) - cross(hip - c_thigh, -F_hip))
    F_ankle = M_LEG * (a_leg - g) + F_knee
    M_ankle = (inertia(M_LEG, L_leg, .302) * th[leg][2] + M_knee
               - cross(ankle - c_leg, F_ankle) - cross(knee - c_leg, -F_knee))

    w = slice(off - start, n - 10)      # from seat-off; the last 10 frames are not reliable
    grf_y = F_ankle[1] + M_FEET * G
    return {k: v[..., w] for k, v in dict(
        t=(np.arange(n) - (off - start)) / FS, hip=M_hip / 2, knee=-M_knee / 2, ankle=M_ankle / 2,
        F_hip=np.hypot(*F_hip) / 2, F_knee=np.hypot(*F_knee) / 2, F_ankle=np.hypot(*F_ankle) / 2,
        grf_y=grf_y, floor_x=F_ankle[0], floor_y=F_ankle[1], cop=M_ankle / grf_y,
        knee_xy=knee - ankle, hip_xy=hip - ankle, hat_xy=c_hat - ankle, hand_xy=hand - ankle).items()}


def at(trial, hand_force, when=T_EVAL, **options):
    """Main variables of one trial at one instant. Moments in N m/kg, distances in cm."""
    q = inverse_dynamics(trial, hand_force, **options)
    f = lambda v: np.interp(when, q["t"], v)
    early = q["t"] <= .4
    # The knee moment is almost all due to the floor force: vertical part x horizontal distance to
    # the knee, and horizontal part x height of the knee. The rest is weight and inertia of the leg.
    # The perpendicular lever arm of the total floor force combines both parts.
    lever = f(q["knee_xy"][0]) - f(q["ankle"]) * 2 / f(q["floor_y"])
    return dict(hip_moment=f(q["hip"]) / MASS, knee_moment=f(q["knee"]) / MASS, ankle_moment=f(q["ankle"]) / MASS,
                hip_force_N=f(q["F_hip"]), knee_force_N=f(q["F_knee"]), ankle_force_N=f(q["F_ankle"]),
                floor_force_kg=f(q["grf_y"]) / G, peak_hip=q["hip"][early].max() / MASS,
                peak_knee=q["knee"][early].max() / MASS, peak_sum=(q["hip"][early].max() + q["knee"][early].max()) / MASS,
                hand_minus_knee_cm=100 * f(q["hand_xy"][0] - q["knee_xy"][0]),
                hand_minus_hip_cm=100 * f(q["hand_xy"][0] - q["hip_xy"][0]),
                floor_horizontal_N=f(q["floor_x"]), knee_horizontal_distance_cm=100 * lever,
                knee_perpendicular_lever_cm=100 * (f(q["floor_y"]) * lever - f(q["floor_x"]) * f(q["knee_xy"][1]))
                / np.hypot(f(q["floor_x"]), f(q["floor_y"])),
                knee_from_vertical=f(q["floor_y"]) * lever / 2 / MASS,
                knee_from_horizontal=-f(q["floor_x"]) * f(q["knee_xy"][1]) / 2 / MASS)


def table(hand_force=HAND_FORCE, **options):
    return pd.DataFrame({t: at(t, hand_force if t[0] == "A" else 0, **options) for t in TRIALS}).T


def main():
    rows = []
    for t in TRIALS:
        for h in ((0, HAND_FORCE, .30) if t[0] == "A" else (0,)):
            q = inverse_dynamics(t, h)
            rows.append(pd.DataFrame({
                "Trial": t, "Hand_force_BW": h, "Time_from_seatoff_s": q["t"].round(4),
                "Hip_ext_Nm_per_leg": q["hip"], "Knee_ext_Nm_per_leg": q["knee"], "Ankle_pf_Nm_per_leg": q["ankle"],
                "F_hip_N_per_leg": q["F_hip"], "F_knee_N_per_leg": q["F_knee"], "F_ankle_N_per_leg": q["F_ankle"],
                "GRF_y_N": q["grf_y"], "COP_from_ankle_m": q["cop"]}))
    pd.concat(rows).round(4).to_csv(TABLES / "joint_forces_and_moments.csv", index=False)

    result = compare(table())
    show("Step 7. At 0.15 s, hands = 18% of body weight at the wrist", result)
    posture = compare(table(0.0))
    show("Same, with zero hand force in A (effect of posture and movement only)", posture)
    sens = []
    for h in (0, .07, HAND_FORCE, .30):
        for offset in (0, .04, .08):
            c = compare(table(h, hand_offset=offset))
            sens.append(dict(hand_force_BW=h, hand_offset_cm=100 * offset,
                             **{f"{k}_{v}": c.loc[k + "_moment", v] for k in ("hip", "knee") for v in ("change_percent", "p_welch")}))
    sens = pd.DataFrame(sens)
    sens.round(4).to_csv(TABLES / "sensitivity_hand_force.csv", index=False)
    show("Sensitivity to the size and the position of the hand force", sens)
    return result, posture


if __name__ == "__main__":
    main()
