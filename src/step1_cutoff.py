"""Step 1. Choose the cutoff frequency: harmonic analysis and residual analysis."""
from common import *

N = 128
JOINTS = ["Shoulder", "Hip", "Knee", "Ankle"]
CUTOFFS = np.arange(1, 20.01, 0.25)
FREQ = np.arange(N // 2) * FS / N


def spectrum(x):
    """Amplitude of each harmonic after removing the line from the first to the last point.

    The subject starts seated and ends standing, but the FFT assumes a periodic signal.
    """
    return np.abs(np.fft.fft(x - np.linspace(x[0], x[-1], N)))[:N // 2] * 2 / N


def analyse():
    amplitude, residual = {}, {}
    for t in TRIALS:
        d, stop = raw_pixels(t), EVENTS[t][2] + 5
        for m in JOINTS:
            for a in "xy":
                x = d[f"{m} {a}"].values / PX_PER_M * 1000                  # [mm]
                amplitude[t, m, a] = spectrum(x[stop - N:stop])
                s0 = max(0, stop - N - 40)
                part, keep = x[s0:stop + 5], slice(stop - N - s0, stop - s0)
                residual[t, m, a] = np.array(
                    [np.sqrt(np.mean((part - butterworth(part, f))[keep] ** 2)) for f in CUTOFFS])
    return amplitude, residual


def winter_cutoff(r):
    """Cutoff where the residual equals the noise level (line fitted above 12 Hz)."""
    high = CUTOFFS >= 12
    noise = np.polyfit(CUTOFFS[high], r[high], 1)[1]
    below = np.flatnonzero(r <= noise)
    return CUTOFFS[below[0]] if len(below) else np.nan


def main():
    amplitude, residual = analyse()
    power = {}
    for m in JOINTS:
        p = []
        for t in TRIALS:
            c = amplitude[t, m, "x"][1:] ** 2 + amplitude[t, m, "y"][1:] ** 2
            p.append(100 * c[FREQ[1:] <= FC].sum() / c.sum())
        power[m] = np.mean(p)
    cut = np.array([winter_cutoff(r) for r in residual.values()])
    print("\n== Step 1. Cutoff frequency")
    print("Signal power up to 6 Hz [%]:", {k: round(float(v), 2) for k, v in power.items()})
    print("Residual analysis: median %.2f Hz, interquartile range %.2f-%.2f Hz"
          % (np.nanmedian(cut), *np.nanpercentile(cut, [25, 75])))
    return amplitude, residual


if __name__ == "__main__":
    main()
