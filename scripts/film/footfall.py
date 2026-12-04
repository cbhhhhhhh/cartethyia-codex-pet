"""Measure horizontal ground travel from the lower silhouette of a green-screen take.

Run on the original movie with the intended travel interval. Inspect the feet
and prop placement before adopting these estimates in the character's cuts.
"""
import argparse
import json

import cv2
import numpy as np


def measure(path, start, end, facing_right):
    cap = cv2.VideoCapture(str(path))
    cap.set(cv2.CAP_PROP_POS_FRAMES, start)
    samples = []
    previous = None
    for _ in range(start, end):
        ok, frame = cap.read()
        if not ok:
            raise ValueError("Short take")
        side = len(frame)
        b, g, r = cv2.split(frame.astype(np.int16))
        mask = np.uint8(g - np.maximum(r, b) < 90)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        if count < 2:
            raise ValueError("Missing silhouette")
        body = 1 + np.argmax(stats[1:, 4])
        bottom = sum(stats[body, [1, 3]])
        # A high-contrast silhouette keeps pale stockings and dark boots
        # measurable even when their luminance matches the green screen.
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = np.where(labels == body, 112 + gray//2, 0).astype(np.uint8)
        if previous is not None:
            last, floor = previous
            top = max(0, floor - side//9)
            stop = min(side, floor + side//14)
            flow = cv2.calcOpticalFlowFarneback(last[top:stop], gray[top:stop],
                                               None, .5, 4, 21, 4, 7, 1.5, 0)
            strip = slice(max(0, floor-top-side//36), floor-top)
            shoe = last[top:stop][strip] > 0
            vx = flow[strip, :, 0][shoe] * (-1 if facing_right else 1)
            # Discard the foot swinging forward and isolated fast outliers.
            planted = vx[(vx >= -0.4) & (vx <= side*.055)]
            samples.append(float(np.median(planted)) if len(planted) > 24 else np.nan)
        previous = gray, bottom
    cap.release()
    valid = np.flatnonzero(np.isfinite(samples))
    if len(valid) < 4:
        raise ValueError("No clear ground contact")
    velocity = np.maximum(0, np.interp(np.arange(len(samples)), valid, np.array(samples)[valid]))
    velocity = np.convolve(np.pad(velocity, 2, mode="edge"), [.1,.2,.4,.2,.1], mode="valid")
    distance = np.r_[0, np.cumsum(velocity)]*1044/side
    keys = [*range(0, len(distance)-1, 4), len(distance)-1]
    return dict(travelFrames=[start, end], facesRight=facing_right,
                stride=[[start+i, round(float(distance[i]))] for i in keys])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("movie")
    p.add_argument("start", type=int)
    p.add_argument("end", type=int)
    p.add_argument("--leftward", action="store_true")
    args = p.parse_args()
    print(json.dumps(measure(args.movie, args.start, args.end, not args.leftward)))
