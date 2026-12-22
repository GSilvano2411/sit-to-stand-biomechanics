"""Step 3. Raw angular positions of the segments, from the filtered points.

Winter's convention: angle of the vector from the distal to the proximal end,
counterclockwise from +x (forward).
"""
from common import *


def segment_angle(d, distal, proximal):
    a = np.degrees(np.unwrap(np.arctan2(d[f"{proximal}_y_m"] - d[f"{distal}_y_m"],
                                        d[f"{proximal}_x_m"] - d[f"{distal}_x_m"])))
    return a + 360 * np.round((130 - np.median(a)) / 360)     # the seated thigh is near 180 deg


def main():
    pos, rows, summary = pd.read_csv(TABLES / "filtered_positions_6Hz.csv"), [], {}
    for t in TRIALS:
        start, off, end = EVENTS[t]
        d = pos[pos.Trial == t].reset_index(drop=True)
        r = pd.DataFrame({"Trial": t, "Frame": d.Frame, "Time_from_seatoff_s": (d.Frame - off) / FS})
        r["theta_foot"] = segment_angle(d, "Toe", "Ankle")
        r["theta_leg"] = segment_angle(d, "Ankle", "Knee")
        r["theta_thigh"] = segment_angle(d, "Knee", "Hip")
        r["theta_trunk"] = segment_angle(d, "Hip", "Shoulder")
        r["knee_flexion"] = r.theta_thigh - r.theta_leg
        r["hip_flexion"] = r.theta_thigh - r.theta_trunk
        r["trunk_lean"] = 90 - r.theta_trunk
        rows.append(r)
        m = r[(r.Frame >= start) & (r.Frame <= end)]
        summary[t] = dict(max_trunk_lean=m.trunk_lean.max(), max_hip_flexion=m.hip_flexion.max(),
                          knee_flexion_at_seat_off=m.knee_flexion[m.Frame == off].iloc[0])
    pd.concat(rows).round(3).to_csv(TABLES / "segment_angles.csv", index=False)
    result = compare(pd.DataFrame(summary).T)
    show("Step 3. Angles [deg]", result)
    return result


if __name__ == "__main__":
    main()
