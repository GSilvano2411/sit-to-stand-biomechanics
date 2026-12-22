"""Step 0. Joint positions from a side-view video, with MediaPipe Pose Landmarker.

A detector first finds the person in the frame; then a neural network (BlazePose) gives 33
body points (x, y and a visibility from 0 to 1). In VIDEO mode the person is tracked between
frames. We keep the 9 points of one side of the body.

    python src/step0_mediapipe.py A1.mov --flip

Writes, in the current folder:
    <name>_coordinates_px.csv   positions in pixels, y axis pointing DOWN (copy it to data/mediapipe)
    <name>_annotated.mp4        video with the points and the frame number (to find the events)
    <name>_frame1.png           first frame

--flip            the subject faces the LEFT of the image: x is mirrored in the CSV, so he faces +x
--side            side of the body to export; "auto" takes the one with the higher visibility
--model           lite / full / heavy (heavy: most accurate, slowest); downloaded the first time
--min-visibility  points below it are replaced by a linear interpolation (0.5; we used 0.2 for B8)
"""
import argparse
import os
import sys
import urllib.request

import cv2
import numpy as np
import pandas as pd
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
             "pose_landmarker_{v}/float16/latest/pose_landmarker_{v}.task")

MARKERS = ["Ear", "Shoulder", "Elbow", "Wrist", "Hip", "Knee", "Ankle", "Heel", "Toe"]
IDX = {  # MediaPipe landmark indices (left, right)
    "Ear": (7, 8), "Shoulder": (11, 12), "Elbow": (13, 14), "Wrist": (15, 16),
    "Hip": (23, 24), "Knee": (25, 26), "Ankle": (27, 28), "Heel": (29, 30), "Toe": (31, 32),
}
SEGMENTS = [("Ear", "Shoulder"), ("Shoulder", "Elbow"), ("Elbow", "Wrist"), ("Shoulder", "Hip"),
            ("Hip", "Knee"), ("Knee", "Ankle"), ("Ankle", "Heel"), ("Heel", "Toe"), ("Ankle", "Toe")]


def get_model(variant: str) -> str:
    path = f"pose_landmarker_{variant}.task"
    if not os.path.exists(path):
        url = MODEL_URL.format(v=variant)
        print(f"Downloading model {url} ...")
        urllib.request.urlretrieve(url, path)
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--side", choices=["auto", "left", "right"], default="auto")
    ap.add_argument("--model", choices=["lite", "full", "heavy"], default="heavy")
    ap.add_argument("--flip", action="store_true",
                    help="subject faces the LEFT of the image: mirror x in the CSV so he faces +x")
    ap.add_argument("--min-visibility", type=float, default=0.5,
                    help="points below this visibility are treated as missing and interpolated")
    args = ap.parse_args()

    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        sys.exit(f"Cannot open video: {args.video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    base = os.path.splitext(os.path.basename(args.video))[0]

    options = vision.PoseLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=get_model(args.model)),
        running_mode=vision.RunningMode.VIDEO,
        num_poses=1,
        min_pose_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )

    rows, frames = [], []
    with vision.PoseLandmarker.create_from_options(options) as landmarker:
        i = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            i += 1
            if i == 1:
                cv2.imwrite(f"{base}_frame1.png", frame)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            res = landmarker.detect_for_video(img, int(round((i - 1) * 1000.0 / fps)))
            rec = {"Frame": i}
            if res.pose_landmarks:
                lms = res.pose_landmarks[0]
                for side, s in (("L", 0), ("R", 1)):
                    for m in MARKERS:
                        lm = lms[IDX[m][s]]
                        vis = lm.visibility if lm.visibility is not None else 1.0
                        rec[f"{side}_{m}_x"] = lm.x * W
                        rec[f"{side}_{m}_y"] = lm.y * H
                        rec[f"{side}_{m}_v"] = vis
            rows.append(rec)
            frames.append(frame)
    cap.release()
    if not rows:
        sys.exit("The video has no frames.")

    df = pd.DataFrame(rows)
    side = args.side
    if side == "auto":
        vl = df.filter(regex=r"^L_.*_v$").mean().mean() if "L_Hip_v" in df else 0
        vr = df.filter(regex=r"^R_.*_v$").mean().mean() if "R_Hip_v" in df else 0
        side = "left" if vl >= vr else "right"
        print(f"Side chosen automatically: {side} (mean visibility L={vl:.2f}, R={vr:.2f})")
    S = "L" if side == "left" else "R"

    out = pd.DataFrame({"Frame": df["Frame"]})
    n_missing = {}
    for m in MARKERS:
        for a in "xy":
            col = f"{S}_{m}_{a}"
            s = df[col] if col in df else pd.Series(np.nan, index=df.index)
            v = df.get(f"{S}_{m}_v", pd.Series(0.0, index=df.index))
            s = s.where(v >= args.min_visibility)
            n_missing[m] = int(s.isna().sum())
            out[f"{m} {a}"] = s.interpolate(limit_direction="both")
    draw = out.copy()          # unmirrored, for the annotated video
    if args.flip:
        for m in MARKERS:
            out[f"{m} x"] = W - out[f"{m} x"]
    csv_path = f"{base}_coordinates_px.csv"
    out.round(2).to_csv(csv_path, index=False)

    # annotated video with frame numbers
    vw = cv2.VideoWriter(f"{base}_annotated.mp4", cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
    for k, frame in enumerate(frames):
        r = draw.iloc[k]
        pts = {m: (r[f"{m} x"], r[f"{m} y"]) for m in MARKERS}
        for a, b in SEGMENTS:
            if not (np.isnan(pts[a][0]) or np.isnan(pts[b][0])):
                cv2.line(frame, tuple(map(int, pts[a])), tuple(map(int, pts[b])), (255, 255, 255), 3)
        for m, p in pts.items():
            if not np.isnan(p[0]):
                cv2.circle(frame, tuple(map(int, p)), 8, (77, 96, 240), -1)
        cv2.putText(frame, f"Frame {k + 1}", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (0, 0, 0), 6)
        cv2.putText(frame, f"Frame {k + 1}", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (255, 255, 255), 2)
        vw.write(frame)
    vw.release()

    print(f"\nVideo: {W}x{H} px, {fps:.2f} fps, {len(out)} frames")
    print(f"Side exported: {side}" + ("  (x mirrored: subject facing left in the video)" if args.flip else ""))
    print(f"CSV:  {csv_path}")
    print(f"Video with frame numbers: {base}_annotated.mp4")
    print(f"First frame: {base}_frame1.png")
    bad = {m: n for m, n in n_missing.items() if n}
    if bad:
        print("Frames with low visibility (filled by linear interpolation):", bad)
    if len(out) < 128:
        print("Warning: fewer than 128 frames; the harmonic analysis (N = 128) needs a longer recording.")


if __name__ == "__main__":
    main()
