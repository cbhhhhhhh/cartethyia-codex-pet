"""Lay out unmodified Mac reference and installed Windows screenshots at matched widths."""
import argparse,os
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
p=argparse.ArgumentParser();p.add_argument("screens",type=Path);p.add_argument("out",type=Path)
a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
root=Path(__file__).resolve().parents[1];base=root/"docs/qa/0.4.2"
font=ImageFont.truetype(str(Path(os.environ["WINDIR"])/"Fonts/msyh.ttc"),18)
for k,label in (("movie-library","已安装角色的动作预览"),("download-library","未下载角色"),("restore-library","恢复旧版角色"),("welcome","首次向导")):
    board=Image.new("RGB",(1000,500),"#edf0f2");pen=ImageDraw.Draw(board)
    pen.text((12,7),label,font=font,fill="#263441")
    for col,(source,platform) in enumerate(((base,"macOS"),(a.screens,"Windows"))):
        im=Image.open(source/(k+".png")).convert("RGB")
        im.thumbnail((484,410),Image.Resampling.LANCZOS)
        board.paste(im,(col*500+(500-im.width)//2,60+(410-im.height)//2))
        pen.text((col*500+14,36),platform,font=font,fill="#33495b")
    board.save(a.out/("ui-"+k+".webp"),quality=89)
