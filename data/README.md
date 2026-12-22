# Data

| File | Content |
|---|---|
| `mediapipe/<trial>_coordinates_px.csv` | Position of 9 body points in every frame of the side video, in pixels (1920 × 1080). x is already mirrored, so the subject faces +x. **y points down.** Unfiltered. |
| `trials.csv` | Condition, start, seat-off and end frames, and clock offset between the two phones (`t_scale = t_side + offset`). |
| `scale_dial_readings.csv` | Reading of the analog scale in every frame of its video, zeroed before the movement. **This is what the dial shows, not the true force** (see step 6). |
| `dial_template.npz` | Map of the whole dial, used only by `src/read_dial.py`. |

**Trials.** A1–A8: hands on the table. B1–B8: arms crossed. B7 is not used: the subject crossed his arms
during the movement, not before. This was decided before computing any force.

**Events.** Frame numbers start at 1.
- *Start*: last frame, before the peak forward velocity of the trunk, where that velocity is below 10 % of the peak.
- *Seat-off*: the buttocks leave the rear half of the seat. Judged by eye, frame by frame (± 3 frames, 0.05 s).
- *End*: hip velocity below 5 % and trunk velocity below 10 % of their peaks for 6 frames. In B8 it was set by hand,
  because the pose estimation fails just after it.

**Calibration.** 510 px/m, uncertainty about ± 2 %. A 1 m tape next to the table gives 534 px/m, but the subject sits
farther from the camera; with 534 px/m he would be 1.69 m tall instead of about 1.77 m with shoes.

The original videos are not included because of their size (about 1.3 GB).
