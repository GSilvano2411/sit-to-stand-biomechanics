"""Step 4. Fit a polynomial to each segment angle and compare it with the raw angle."""
from common import *

ORDER = dict(theta_leg=8, theta_thigh=6, theta_trunk=6)
_angles = None


def fit(trial, segment, order):
    """Least squares from start to end, with normalized time tau in [0, 1].

    Returns tau, the raw angle [deg], the polynomial and the duration [s].
    """
    global _angles
    if _angles is None:
        _angles = pd.read_csv(TABLES / "segment_angles.csv")
    start, _, end = EVENTS[trial]
    d = _angles
    y = d[(d.Trial == trial) & (d.Frame >= start) & (d.Frame <= end)][segment].values
    tau = np.linspace(0, 1, len(y))
    coef = np.linalg.lstsq(np.vander(tau, order + 1, increasing=True), y, rcond=None)[0]
    return tau, y, np.polynomial.Polynomial(coef), (len(y) - 1) / FS


def rmse(trial, segment, order):
    tau, y, p, _ = fit(trial, segment, order)
    return np.sqrt(np.mean((y - p(tau)) ** 2))


def main():
    coefs, curves = [], []
    for t in TRIALS:
        start, off, end = EVENTS[t]
        frames = np.arange(start, end + 1)
        out = pd.DataFrame({"Trial": t, "Frame": frames, "Time_from_seatoff_s": ((frames - off) / FS).round(4)})
        for s in SEGMENTS:
            tau, y, p, T = fit(t, s, ORDER[s])
            e = y - p(tau)
            coefs.append(dict(Trial=t, Angle=s, Order=ORDER[s], T_s=round(T, 5),
                              RMSE_deg=round(np.sqrt((e ** 2).mean()), 3),
                              R2=round(1 - (e ** 2).sum() / ((y - y.mean()) ** 2).sum(), 5),
                              **{f"b{i}": c for i, c in enumerate(p.coef)}))
            out[s + "_raw_deg"], out[s + "_fit_deg"] = y.round(3), p(tau).round(3)
            out[s + "_omega_deg_s"] = (p.deriv(1)(tau) / T).round(2)
            out[s + "_alpha_deg_s2"] = (p.deriv(2)(tau) / T ** 2).round(1)
        curves.append(out)
    coefs = pd.DataFrame(coefs)
    coefs.to_csv(TABLES / "polynomial_coefficients.csv", index=False)
    pd.concat(curves).to_csv(TABLES / "polynomial_fits.csv", index=False)
    show("Step 4. Polynomials: RMSE [deg] and R2",
         coefs.groupby("Angle").agg(order=("Order", "first"), RMSE_mean=("RMSE_deg", "mean"),
                                    RMSE_max=("RMSE_deg", "max"), R2_min=("R2", "min")))


if __name__ == "__main__":
    main()
