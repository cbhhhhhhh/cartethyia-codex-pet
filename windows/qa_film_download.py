"""Run one real public role update and its optional 2K install, using an isolated role store."""
import argparse,json,os,sys,time
from pathlib import Path
a=argparse.ArgumentParser();a.add_argument("install",type=Path);a.add_argument("emptyHome",type=Path);a.add_argument("out",type=Path);a.add_argument("--role",default="lily")
v=a.parse_args();home=v.emptyHome.resolve();app=v.install.resolve()
if home.exists() and any(home.iterdir()):raise ValueError("Choose an empty isolated store")
os.environ["PET_PLUS_HOME"]=str(home)
sys.path[:0]=[str(app/"windows"),str(app/"src")]
import characters,film_assets
events=[]
def meter(done,total):
 if done==0 or done==total or len(events)==0 or done>=events[-1][0]+64*1024*1024:events.append((done,total))
t=time.monotonic();role=characters.update(v.role,True,meter)
assert role["updated"]
base=characters.latest_root(v.role);info=characters.metadata(base)
standard=time.monotonic()-t
pos=len(events);t=time.monotonic()
hd=film_assets.download_hd(base,meter)
assert (hd/"manifest.json").is_file()
result=dict(role=v.role,version=info["version"],standardSeconds=round(standard,2),highDefinitionSeconds=round(time.monotonic()-t,2),downloadNotifications=len(events),standardProgress=pos,portableVerified=len(characters.read(hd/"manifest.json")["clips"]))
v.out.parent.mkdir(parents=True,exist_ok=True);v.out.write_text(json.dumps(result,indent=2),encoding="utf8")
print(json.dumps(result))
