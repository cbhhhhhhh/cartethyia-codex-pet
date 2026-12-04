"""Export full-size color and opacity from an Apple HEVC-with-alpha master.

Run on macOS with the decoder built from movie.swift. The resulting H.264
track can be decoded without Apple frameworks. Each half is 2048 square.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess as sp
import tempfile
import zipfile


def digest(path):
    result = sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            result.update(block)
    return result.hexdigest()


def inspect(path, expected):
    raw = sp.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-show_entries",
        "stream=codec_name,width,height,avg_frame_rate,nb_read_frames", "-of", "json", path])
    track, = json.loads(raw)["streams"]
    if (track["codec_name"], track["width"], track["height"],
        track["avg_frame_rate"], int(track["nb_read_frames"])) != ("h264",2048,4096,"24/1",expected):
        raise ValueError(f"Invalid portable movie {path.name}")


def convert(decoder, master, dest, frames):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        part = Path(scratch)/"movie.mp4"
        filters = ("[0]split=2[c][a];[a]alphaextract,format=rgb24[m];"
                   "[c]format=rgb24[p];[p][m]vstack,"
                   "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[out]")
        with sp.Popen([decoder,"decode",master],stdout=sp.PIPE) as source:
            try:
                sp.run(["ffmpeg","-v","error","-f","rawvideo","-pix_fmt","bgra",
                        "-s","2048x2048","-r","24","-i","-","-filter_complex_threads","2",
                        "-filter_complex",filters,"-map","[out]","-an","-c:v","libx264",
                        "-threads","4","-preset","fast","-crf","14","-g","12","-bf","0",
                        "-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709",
                        "-movflags","+faststart",part],stdin=source.stdout,check=True)
            finally:
                source.stdout.close()
        if source.returncode:
            raise ValueError(f"Cannot decode {master.name}")
        inspect(part,frames)
        part.replace(dest)


def bundle(role, version, entries, dest):
    meta = dict(schemaVersion=1, id=role, version=version, width=2048, height=4096, fps=24,
                layout="premultiplied-rgb-over-grayscale-alpha", matrix="bt709", range="limited",
                clips={})
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        partial = Path(scratch)/"tracks.zip"
        with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_STORED) as out:
            for key, master, track, frames in entries:
                if not key.isascii() or not key.replace("-","").replace("_","").isalnum() or key in meta["clips"]:
                    raise ValueError("Invalid or duplicate movie ID")
                path = "films/"+key+".mp4"
                meta["clips"][key] = dict(file=path,frames=frames,sha256=digest(track),
                                          masterSHA256=digest(master))
                out.write(track,path)
            out.writestr("manifest.json",json.dumps(meta,indent=2,sort_keys=True)+"\n")
        partial.replace(dest)
    dest.with_name(dest.name+".sha256").write_text(digest(dest)+"  "+dest.name+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    parser.add_argument("decoder", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    meta = json.loads((args.pack/"character.json").read_text())
    book = json.loads((args.pack/"pet-plus.json").read_text())
    entries = []
    args.destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch:
        for spec in book["clips"].values():
            cut = spec["film"]
            path = args.pack/cut["master"]
            if path.resolve().parent != (args.pack/"films").resolve():
                raise ValueError("Unexpected master path")
            out = Path(scratch)/(str(len(entries))+".mp4")
            convert(args.decoder.resolve(),path,out,spec["frames"])
            entries.append((cut["id"],path,out,spec["frames"]))
        bundle(meta["id"],meta["version"],entries,args.destination)
