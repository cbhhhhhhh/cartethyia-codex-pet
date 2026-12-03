"""Derive a battery-friendly Mac track and presentation-time click mask."""
import argparse
from pathlib import Path
import subprocess as sp
import tempfile


def build(media, key, encoder):
    src=media/(key+".mov")
    native=media/(key+"-small.mov")
    mask=media/(key+".mask")
    with tempfile.TemporaryDirectory(dir=media) as tmp:
        out=Path(tmp)/native.name
        # The rendered HEVC stores premultiplied BGRA. Scale the four channels
        # together, retaining the edge coverage of hair and the violin bow.
        p=sp.Popen([encoder,"decode",src],stdout=sp.PIPE)
        q=sp.Popen(["ffmpeg","-v","error","-f","rawvideo","-pix_fmt","bgra","-s","2048x2048","-r","24",
                    "-i","-","-vf","scale=512:512:flags=area","-pix_fmt","bgra","-f","rawvideo","-"],
                   stdin=p.stdout,stdout=sp.PIPE)
        p.stdout.close()
        r=sp.Popen([encoder,"encode",out,"512","512","24"],stdin=q.stdout)
        q.stdout.close()
        status=[r.wait(),q.wait(),p.wait()]
        if any(status):
            raise RuntimeError(f"native encode failed {status}")
        data=sp.check_output(["ffmpeg","-v","error","-i",media/(key+".mp4"),"-vf",
                              "crop=640:640:0:640,scale=96:96:flags=area:out_range=full,format=gray",
                              "-f","rawvideo","-"])
        n=int(sp.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries",
                               "stream=nb_frames","-of","csv=p=0",src]))
        if len(data)!=n*96*96:
            raise ValueError("mismatched mask and master")
        packed=bytearray(len(data)//8)
        for i,a in enumerate(data):
            if a>30:
                packed[i//8] |= 128 >> (i%8)
        if any(not any(packed[i:i+1152]) for i in range(0,len(packed),1152)):
            raise ValueError("empty hit mask")
        mask.write_bytes(packed)
        out.replace(native)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("media",type=Path)
    parser.add_argument("key")
    parser.add_argument("--encoder",type=Path,default=Path("bin/movie"))
    args=parser.parse_args()
    build(args.media,args.key,args.encoder)
