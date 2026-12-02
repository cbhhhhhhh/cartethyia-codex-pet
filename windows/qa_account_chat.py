"""Make one synthetic chat and one whisper through the installed, signed-in Codex route."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qa_account import account_home

parser = argparse.ArgumentParser()
parser.add_argument("install", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--model",default="gpt-6.2-sol")
parser.add_argument("--whisper-model", help="Select a separate explicit Codex channel for whispers")
args = parser.parse_args()
app = args.install.resolve()
sys.path[:0] = [str(app / "windows"), str(app / "src")]
with account_home() as (home, _), tempfile.TemporaryDirectory(prefix="cart-account-chat-") as local:
    (home / "sessions").mkdir(exist_ok=True)
    os.environ["LOCALAPPDATA"] = local
    from app import QApplication, Companion, QLocalServer
    from dialogue import Rules

    gui = QApplication([])
    gui.setQuitOnLastWindowClosed(False)
    owner = Companion("qa-account-chat", QLocalServer())
    owner.tick.stop()
    owner.config.update(persona="你是纸船，只说一句中文。", blockedWords="地名，天气",
                        chatSource="codex", whisperSource="inherit", codexModel=args.model,
                        notifications=False, randomActions=False, voiceChat=False, voiceWhisper=False)
    if args.whisper_model:
        owner.config.update(whisperSource="codex", whisperCodexModel=args.whisper_model)
    errors = []
    owner.finished.connect(lambda ident, result, error: errors.append(bool(error)))
    result = {}
    try:
        for mode in ("chat", "whisper"):
            attempts = []
            for attempt in range(2):
                errors.clear()
                start = time.monotonic()
                owner.chat("请用一句话问候纸船。" if mode == "chat" else "", None,
                           whisper=mode == "whisper")
                while owner.cancel is not None and time.monotonic() - start < 120:
                    gui.processEvents()
                    time.sleep(.01)
                attempts.append(dict(elapsed_s=round(time.monotonic() - start, 2),
                                     ok=errors == [False] and owner.card.mode == "reply"))
                if attempts[-1]["ok"]:
                    break
            assert attempts[-1]["ok"], (mode, attempts)
            assert Rules(owner.config).allows(owner.card.body.text())
            assert owner.history and len(owner.history) == 1
            assert not owner.work.ledger.view()["options"]
            result[mode] = dict(attempts=attempts, guarded_reply=True,
                                independent_meter=("聊天" if mode == "chat" else "碎碎念") + " · codex" in owner.work.ledger.pet)
            assert result[mode]["independent_meter"]
            args.output.write_text(json.dumps(result, indent=2), encoding="utf8")
        markers = list((Path(local) / "CartethyiaPet/pet-threads").glob("*"))
        assert len(markers) >= 2
        result.update(model=args.model, whisper_model=args.whisper_model or args.model,
                      whisper_source=owner.config["whisperSource"], marked_companion_threads=len(markers),
                      work_roots=0, persisted_chat_rounds=1)
        args.output.write_text(json.dumps(result, indent=2), encoding="utf8")
        print(json.dumps(result))
    finally:
        owner.shutdown()
        for widget in gui.topLevelWidgets():
            widget.hide()
