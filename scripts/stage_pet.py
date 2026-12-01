"""Stage a complete, independently distributable role for either desktop build."""
from pathlib import Path
import shutil
import sys

def stage_pet(root, destination, role="cartethyia"):
    source = root/"art/pets"/role
    sys.path.insert(0,str(root/"src"))
    from characters import validate
    validate(source)
    shutil.copytree(source,destination,dirs_exist_ok=True,ignore=shutil.ignore_patterns(".*"))

if __name__=="__main__":
    stage_pet(Path(__file__).resolve().parents[1],Path(sys.argv[1]),*sys.argv[2:])
