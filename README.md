# Standing up from a chair, with and without arm support

**How does pushing on a table change the way we stand up, and how much does it unload the hip and the knee?**
We answer with a phone video, pose estimation (MediaPipe) and 2D inverse dynamics.

Term project of the Biomechanics course, National Taiwan University of Science and Technology (NTUST), Fall 2026.
Josias Mendez · Ian Ruiz Diaz · Guido Bäumer · Gonzalo Silvano · Misael Cuevas

![Both conditions side by side](docs/images/comparison.gif)

*Left: hands on the table (A). Right: arms crossed (B). Red dot: center of mass. Real time, then slow motion.*

## Results

One subject (1.74 m, 65.6 kg), 8 trials of A and 7 of B. Moments and forces are per leg, 0.15 s after the body leaves
the seat, the instant where the hand force is known.

| | A: hands on table | B: arms crossed | A vs. B | p (Welch) |
|---|---|---|---|---|
| **Hip extensor moment** [N·m/kg] | 0.65 ± 0.07 | 0.90 ± 0.05 | **−27 %** | < 0.001 |
| **Knee extensor moment** [N·m/kg] | 0.54 ± 0.11 | 0.66 ± 0.09 | **−19 %** (see below) | 0.030 |
| Hip reaction force [N] | 188 ± 6 | 259 ± 8 | −27 % | < 0.001 |
| Knee reaction force [N] | 256 ± 7 | 331 ± 9 | −22 % | < 0.001 |
| Maximum trunk lean | 43 ± 3° | 33 ± 3° | +10° | < 0.001 |
| Peak upward velocity of the center of mass [m/s] | 0.76 ± 0.05 | 0.89 ± 0.10 | −14 % | 0.015 |

- **The hip is helped by the hands.** They carry about 12 kg, 18 % of the body weight, 32 cm in front of the hip.
- **The knee result is less certain.** The hands are almost above the knee, so their force hardly changes its moment;
  most of the change comes from the different movement. If the hand force acts at the palm (8 cm in front of the wrist)
  instead of at the wrist, the knee moment falls only 8 % (p = 0.30) and the hip moment 35 %.

![Joint moments](results/figures/7b_moments.png)

## Method

| Step | File | What it does |
|---|---|---|
| 0 | `step0_mediapipe.py` | 33 body points per frame with MediaPipe Pose (BlazePose); we keep 9 |
| 1 | `step1_cutoff.py` | Harmonic analysis (FFT, N = 128) and Winter's residual analysis → cutoff of 6 Hz |
| 2 | `step2_filter.py` | Pixels to metres, second-order Butterworth filter, forward and backward |
| 3 | `step3_angles.py` | Raw angle of each segment, `atan2(Δy, Δx)` |
| 4 | `step4_polynomials.py` | Polynomial fitted to each angle (leg: order 8; thigh and trunk: order 6) and its derivatives |
| 5 | `step5_center_of_mass.py` | Center of mass of the body from 7 segments (Dempster), velocity and acceleration |
| 6 | `step6_hand_force.py` | Hand force = total force (video) − force on the feet (scale) |
| 7 | `step7_inverse_dynamics.py` | Newton-Euler for 3 segments, from the trunk to the ankle |
| 8 | `step8_figures.py` | Figures |

<img src="docs/images/setup.png" width="48%" alt="Setup: table, chair, analog scale under the feet"> <img src="docs/images/free_body_diagram.png" width="48%" alt="Free-body diagrams of the three segments">

**No force plate.** The calculation starts at the trunk, so the floor force is a result, not an input. We use it as a
check: the center of pressure must stay inside the foot. It did not with a rigid trunk, so the center of mass of the
head, arms and trunk is taken from the measured points in every frame.

**The scale.** An analog bathroom scale under the feet was filmed with a second phone, and the two videos were
synchronized with a clap. Its disc overshoots and even goes below zero, so the reading is not the true force. We model
the disc as a ball that falls and bounces on the true force (error 1.9 kg; ordinary spring 9.5 kg) and use only the first
peak. In B there are no hands, so the difference between video and scale (6.4 kg) is the error of the method. We
subtract it: 18.4 − 6.4 = 12 kg.

**Sign convention.** The subject faces +x, y points up, counterclockwise is positive. Extensor moments (hip, knee) and
plantarflexor moments (ankle) are positive.

## Run it

```bash
git clone https://github.com/GSilvano2411/sit-to-stand-biomechanics.git
cd sit-to-stand-biomechanics
pip install -r requirements.txt
python src/run_all.py
```

It takes less than a minute and rewrites everything in `results/`. The videos are not needed: the analysis starts from the
points in `data/`. To process a new video:

```bash
python src/step0_mediapipe.py my_video.mov --flip    # --flip if the subject faces left
```

## Follow the calculation in Excel

[`excel/Step_by_step_A1.xlsx`](excel/Step_by_step_A1.xlsx) (hands on the table) and
[`excel/Step_by_step_B1.xlsx`](excel/Step_by_step_B1.xlsx) (arms crossed) contain the whole calculation of one trial with
visible formulas: pixels, filter, angles, polynomials, center of mass, forces and moments. The sheet `Results` compares
Excel with Python; they give the same values. To make the workbook of another trial: `python src/make_excel.py B3`.

## Folders

```
data/           MediaPipe points, events, scale readings (see data/README.md)
src/            analysis, one file per step
excel/          the calculation of two trials, with formulas
results/        tables (CSV) and figures (PNG)
presentation/   final presentation
docs/           diagrams, photos and the comparison video
```

## Limits

- One healthy subject. The p values describe his trials, not a population, and are not corrected for multiple comparisons.
- The hand force is one average value at one instant, with a wide 95 % interval (4.5 to 20 kg). Only its vertical part is known.
- 2D model, one camera, two equal legs, segment masses from the literature.
- The absolute moments depend on the trunk model more than the comparison between A and B.
- Forces are valid only after seat-off, because before it the chair carries an unknown part of the weight.

## References

1. Winter DA. *Biomechanics and Motor Control of Human Movement*, 4th ed. Wiley, 2009.
2. Schenkman M, et al. Whole-body movements during rising to standing from sitting. *Phys Ther* 1990;70(10):638–648.
3. Yoshioka S, et al. Computation of the kinematics and the minimum peak joint moments of sit-to-stand movements. *BioMed Eng OnLine* 2007;6:26.
4. Bazarevsky V, et al. BlazePose: On-device real-time body pose tracking. CVPR Workshop, 2020.

The code is under the [MIT license](LICENSE). The photos and videos show a real person and are not covered by it.
