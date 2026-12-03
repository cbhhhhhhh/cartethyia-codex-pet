"""Insert a complete held performance, omitting its duplicated last pose.

Zero-based. The still at frame F of the original is the reference for both
ends of the sustained take. The held range is [F, F + N - 1).
"""
import argparse
from pathlib import Path
import subprocess as sp


def count(path):
    return int(sp.check_output(["ffprobe","-v","error","-select_streams","v:0",
                               "-show_entries","stream=nb_frames","-of","csv=p=0",path]))


def join(original, held, frame, output):
    n=count(held)
    if n<3 or not 0<frame<count(original)-1:
        raise ValueError("Invalid hold")
    filters=(f"[0]split=2[a][b];[a]trim=end_frame={frame},setpts=PTS-STARTPTS[pre];"
             f"[1]trim=end_frame={n-1},setpts=PTS-STARTPTS[hold];"
             f"[b]trim=start_frame={frame},setpts=PTS-STARTPTS[post];"
             "[pre][hold][post]concat=n=3:v=1:a=0[v]")
    sp.run(["ffmpeg","-v","error","-n","-i",original,"-i",held,"-filter_complex",filters,
            "-map","[v]","-r","24","-c:v","libx264","-preset","fast","-crf","8",
            "-pix_fmt","yuv420p",output],check=True)
    if count(output)!=count(original)+n-1:
        raise ValueError("Unexpected splice duration")
    return [frame,frame+n-1]


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("original",type=Path)
    p.add_argument("held",type=Path)
    p.add_argument("frame",type=int)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    print(join(a.original,a.held,a.frame,a.output))
