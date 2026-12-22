"""Step 2. Pixels to metres, and Butterworth filter at 6 Hz.

Axes: x forward, y up. y = 0 is the bottom edge of the image, not the floor.
"""
from common import *


def main():
    rows, change = [], {m: [] for m in MARKERS}
    for t in TRIALS:
        d, (start, _, end) = raw_pixels(t), EVENTS[t]
        out = {"Trial": t, "Frame": d["Frame"], "Time_s": (d["Frame"] - 1) / FS}
        move = slice(start - 1, end)
        for m in MARKERS:
            x = d[f"{m} x"].values / PX_PER_M
            y = (IMAGE_HEIGHT - d[f"{m} y"].values) / PX_PER_M
            fx, fy = butterworth(x), butterworth(y)
            out[f"{m}_x_m"], out[f"{m}_y_m"] = fx.round(5), fy.round(5)
            change[m].append(1000 * np.sqrt(np.mean((x - fx)[move] ** 2 + (y - fy)[move] ** 2)))
        rows.append(pd.DataFrame(out).iloc[max(0, start - 61):end + 60])
    pd.concat(rows).round({"Time_s": 4}).to_csv(TABLES / "filtered_positions_6Hz.csv", index=False)
    print("\n== Step 2. Mean change of the position by the filter [mm]")
    print({m: round(float(np.mean(v)), 1) for m, v in change.items()})


if __name__ == "__main__":
    main()
