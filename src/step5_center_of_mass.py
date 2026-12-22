"""Step 5. Center of mass of the whole body: 7 segments with Dempster's masses."""
from common import *

# mass fraction (both sides), proximal point, distal point, position from the proximal point
BODY = [(.029, "Ankle", "Toe", .5), (.093, "Knee", "Ankle", .433), (.2, "Hip", "Knee", .433),
        (.497, "Shoulder", "Hip", .5), (.081, "Ear", "Ear", 0), (.056, "Shoulder", "Elbow", .436),
        (.044, "Elbow", "Wrist", .682)]


def velocity(q):
    return np.r_[np.nan, (q[2:] - q[:-2]) * FS / 2, np.nan]


def acceleration(q):
    return np.r_[np.nan, (q[2:] - 2 * q[1:-1] + q[:-2]) * FS ** 2, np.nan]


def main():
    pos, rows, summary = pd.read_csv(TABLES / "filtered_positions_6Hz.csv"), [], {}
    for t in TRIALS:
        d = pos[pos.Trial == t].reset_index(drop=True)
        s, o, e = (f - d.Frame[0] for f in EVENTS[t])
        # position relative to the mean ankle of the movement
        x, y = (sum(m * (d[f"{p}_{a}_m"] * (1 - r) + d[f"{q}_{a}_m"] * r) for m, p, q, r in BODY).values
                - d[f"Ankle_{a}_m"][s:e + 1].mean() for a in "xy")
        r = pd.DataFrame(dict(Trial=t, Frame=d.Frame, Time_from_seatoff_s=(d.Frame - EVENTS[t][1]) / FS,
                              COM_x_m=x, COM_y_m=y, vx=velocity(x), vy=velocity(y),
                              ax=acceleration(x), ay=acceleration(y)))
        r["Fy_total_N"] = MASS * (G + r.ay)
        rows.append(r)
        summary[t] = dict(com_x_at_seat_off_cm=100 * x[o],
                          peak_forward_velocity=np.nanmax(r.vx[s:e + 1]),
                          peak_upward_velocity=np.nanmax(r.vy[s:e + 1]),
                          push_off_acceleration=np.nanmax(r.ay[o - 12:o + 25]),
                          braking_acceleration=np.nanmin(r.ay[o:e + 1]))
    pd.concat(rows).round(5).to_csv(TABLES / "center_of_mass.csv", index=False)
    result = compare(pd.DataFrame(summary).T)
    show("Step 5. Center of mass [cm, m/s, m/s2]", result)
    return result


if __name__ == "__main__":
    main()
