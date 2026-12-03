"""Flatten complete transparent Mac movies over a solid desktop for review.

No retiming, concatenation transitions, frame interpolation or per-part transforms.
The same filter is used for light/dark proofs and the public continuous preview.
"""
import argparse
from pathlib import Path
import subprocess as sp
import tempfile


def main():
    p=argparse.ArgumentParser()
    p.add_argument("decoder",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("movies",nargs="+",type=Path)
    p.add_argument("--background",default="323947")
    p.add_argument("--size",type=int,choices=(384,512,768,1024,2048),default=2048)
    a=p.parse_args()
    bg=bytes.fromhex(a.background)
    if len(bg)!=3:
        p.error("expected six hexadecimal digits")
    # Raw BGRA is premultiplied. Add the missing part of the background once.
    expr=":".join(f"{c}='{c}(X,Y)+{n}*(255-alpha(X,Y))/255'" for c,n in zip("rgb",bg))
    vf=(f"scale={a.size}:{a.size}:flags=area,format=gbrap,geq={expr}:a=255,"
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p")
    with tempfile.TemporaryDirectory(dir=a.output.parent) as tmp:
        dest=Path(tmp)/"proof.mp4"
        with sp.Popen(["ffmpeg","-loglevel","error","-f","rawvideo","-pix_fmt","bgra","-s","2048x2048",
                       "-r","24","-i","-","-vf",vf,"-an","-c:v","libx264","-threads","4","-preset","fast",
                       "-crf","16","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709",
                       "-movflags","+faststart",dest],stdin=sp.PIPE) as out:
            for file in a.movies:
                sp.run([a.decoder,"decode",file],stdout=out.stdin,check=True)
            out.stdin.close()
            if out.wait():
                raise ValueError("Preview encode failed")
        dest.replace(a.output)


if __name__=="__main__":
    main()
