"""Find conservative handoffs using only actual decoded neighboring poses.

The search proposes metadata. It never redraws, blends or interpolates a frame.
A missing match leaves the normal recorded recovery in charge.
"""
import cv2
import numpy as np

import audit


def read_frames(path, frames):
    images, _ = audit.read(path, frames)
    return np.stack(images)


def matches(source, target, direction, limit):
    # Do a coarse search first. Check the full figure, head and eye region
    # and adjacent motion on the short list at the larger audit resolution.
    small = lambda f: np.float32(f[:,::5,::5,:])
    a, b = small(source), small(target)
    for i in range(3, len(a)-4, 2):
        d = np.abs(b[5:limit]-a[i]).mean(axis=(1,2,3))
        if len(d)==0 or d.min()>3.1:
            continue
        options = []
        for j in np.argsort(d)[:5]+5:
            error = cv2.absdiff(source[i],target[j])
            body = float(error.mean())
            face = float(error[13:80,30:98].mean())
            if body>2.65 or face>4.8:
                continue
            # Mismatched eyes or a prop edge can be visible even at low mean
            # error. Limit the fraction of high-contrast changes in the head.
            if (error[13:80,30:98].max(axis=2)>60).mean()>.023:
                continue
            before = np.int16(source[i])-source[i-1]
            after = np.int16(target[j+1])-target[j]
            velocity = float(np.abs(before-after).mean())
            if velocity>3.2:
                continue
            options.append((body+.25*face+.45*velocity, int(j)))
        if options:
            yield [i,direction,min(options)[1]]


def link(cuts, media):
    by_direction = {c["gazeIndex"]:c for c in cuts if "gazeIndex" in c}
    if set(by_direction)!=set(range(16)):
        raise ValueError("Expected sixteen directions")
    frames = {}
    for i, c in by_direction.items():
        n = (media/(c["id"]+".mask")).stat().st_size//1152
        frames[i] = read_frames(media/(c["id"]+".mp4"),n)
    for i, c in by_direction.items():
        links = []
        for j in ((i-1)%16,(i+1)%16):
            links.extend(matches(frames[i],frames[j],j,by_direction[j]["sustain"][1]))
        c["gazeJoins"] = sorted(links)
    return sum(len(c["gazeJoins"]) for c in by_direction.values())
