import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(sys.argv[1]).resolve() / "src")]
from qa_account import probe

deadline_s = int(sys.argv[2]) if len(sys.argv) > 2 else 100
raise SystemExit(0 if probe(deadline_s) else 1)
