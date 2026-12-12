"""Exercise the actual installed Qt card, audio boundary and all three routes on synthetic inputs."""

import argparse, json, os, queue, sys, tempfile, threading, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

parser = argparse.ArgumentParser()
parser.add_argument("install", type=Path)
parser.add_argument("out", type=Path)
parser.add_argument("--sources", nargs="+", choices=("local", "api", "codex"),
                    default=["api", "codex"], help="Model routes to exercise in this run")
args = parser.parse_args()
install = args.install.resolve()
sys.path[:0] = [str(install / "windows"), str(install / "src"), str(Path(__file__).resolve().parent)]
from qa_account import account_home, initialize
from preference import Rpc
from qa_loopback import tool_provider
from dialogue import Rules
from providers import route
from win_credentials import save_key, get_key

runtime = Path(os.environ["LOCALAPPDATA"]) / "CartethyiaPet/runtime"
args.out.parent.mkdir(parents=True, exist_ok=True)


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        assert self.path == "/v1/models"
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"data":[{"id":"qa-model"}]}')

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert request["model"] == "qa-model" and self.path == "/v1/chat/completions"
        if self.server.guard:
            text = str(request["messages"][1:])
            assert "奥斯陆" not in text and "北京" not in text and "上海" not in text
            phrase = "在奥斯陆，明天会下雨。"
        else:
            phrase = "一只小纸船，平稳地绕过木板。"
        body = json.dumps(dict(text=phrase, action="waving", emotion="happy"), ensure_ascii=False)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        try:
            for i in range(0, len(body), 4):
                self.wfile.write(
                    b"data: "
                    + json.dumps({"choices": [{"delta": {"content": body[i : i + 4]}}]}).encode()
                    + b"\n\n"
                )
                self.wfile.flush()
                time.sleep(0.035)
            self.wfile.write(b'data: {"choices":[],"usage":{"total_tokens":32}}\n\ndata: [DONE]\n\n')
            self.wfile.flush()
        except (OSError, ConnectionError):
            pass


with account_home(offline='codex' not in args.sources) as (home, work), tempfile.TemporaryDirectory(prefix="Cartethyia-routes-") as temp, tool_provider(["wait_for_card_check"]) as options:
    (home / "sessions").mkdir()
    local = Path(temp)
    model_root = local / "CartethyiaPet/runtime"
    for f in runtime.rglob("*"):
        if f.is_file() and f.suffix.lower() != ".zip":
            dst = model_root / f.relative_to(runtime)
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.link(f, dst)
    os.environ["LOCALAPPDATA"] = str(local)
    from app import QApplication, Companion, QIcon, QLocalServer, Qt
    from PySide6.QtWidgets import QMenu, QMessageBox
    from PySide6.QtCore import QTimer
    from transport import name
    from common import read
    from model_store import TEXT

    application = QApplication([])
    application.setQuitOnLastWindowClosed(False)
    application.setWindowIcon(QIcon(str(install / "art/cartethyia.ico")))
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.UserAccessOption)
    assert server.listen(name("routes"))
    owner = Companion("routes", server)
    owner.pet.show()
    owner.open_settings()
    owner.settings.hide()
    owner.tick.stop()
    fixture = ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
    threading.Thread(target=fixture.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{fixture.server_port}"
    block = "不要出现地名以及天气。"
    cfg = owner.config
    cfg.update(
        persona=block,
        voiceChat=True,
        voiceWhisper=True,
        weatherEnabled=True,
        weatherCity="北京",
        model=TEXT,
        apiURL=origin + "/v1",
        apiModel="qa-model",
        codexModel="gpt-6.2-sol",
        notifications=False,
        randomActions=False,
    )
    spoken = []
    deltas = []
    weather = []
    displays = []
    owner.speak = lambda line: spoken.append(line)
    owner.weather.current = lambda city: weather.append(city) or "北京正在下雨。"
    owner.stream.connect(lambda i, text: deltas.append(text))
    normal_display = owner.card.display

    def observe_display(mode, text="", *a, **kw):
        if mode in ("reply", "stream", "cue"):
            displays.append(text)
        return normal_display(mode, text, *a, **kw)

    owner.card.display = observe_display

    def pump():
        application.processEvents()
        time.sleep(0.004)

    def until(predicate, seconds=110):
        end = time.monotonic() + seconds
        while not predicate():
            if time.monotonic() > end:
                raise AssertionError("timed out: " + str(owner.card.mode))
            pump()
        pump()

    failures=[]
    last_error=[]
    owner.finished.connect(lambda ident,r,e:last_error.append(e) if e else None)
    def chat(text, **kw):
        before = len(owner.history)
        for attempt in range(3):
            last_error.clear()
            owner.chat(text,None,**kw)
            until(lambda: owner.cancel is None)
            if not last_error: break
            failures.append(dict(route=cfg.get("chatSource"),attempt=attempt+1))
            if attempt==2: raise RuntimeError("Synthetic model route: "+last_error[-1][:160])
        assert owner.card.mode == ("dream" if kw.get("mode")=="dream" else "reply"),(cfg["chatSource"],kw.get("mode"),owner.card.mode,owner.card.body.text()[:120])
        if not kw.get("whisper"):
            assert len(owner.history) == before + 1, owner.card.body.text()
        return owner.card.body.text()

    rpc = Rpc(options,cwd=work, internal=False)
    initialize(rpc)

    def hold_work():
        tool = dict(
            type="function",
            name="wait_for_card_check", deferLoading=False,
            description="Wait for this local UI test to finish.",
            inputSchema={"type": "object", "properties": {}, "additionalProperties": False},
        )
        thread = rpc.call(
            "thread/start",
            dict(cwd=str(work), approvalPolicy="never", sandbox="read-only", dynamicTools=[tool],
                 developerInstructions="Always call the wait_for_card_check tool with {} and wait for its result before answering."),
        )["thread"]["id"]
        turn = rpc.call(
            "turn/start",
            dict(
                threadId=thread,
                input=[
                    dict(
                        type="text",
                        text="You must call wait_for_card_check now with an empty object, wait for its response, then say OK. Use no other tools.",
                    )
                ],
                effort="low",
            ),
        )["turn"]["id"]
        end = time.monotonic() + 60
        observed=[]
        while time.monotonic() < end:
            pump()
            try:
                e = rpc.next_event(0.05)
            except queue.Empty:
                continue
            if e and e.get("params",{}).get("threadId")==thread:
                p=e["params"];m=e.get("method","")
                if "/delta" not in m: observed.append((m,p.get("tool"),(p.get("item") or {}).get("type")))
                if m=="turn/completed": break
            if (
                e
                and e.get("method") == "item/tool/call"
                and e.get("params", {}).get("tool") == "wait_for_card_check"
            ):
                until(
                    lambda: owner.work.last.get("state") == "working"
                    and owner.work.last.get("thread") == thread
                )
                return thread, turn, e["id"]
        raise RuntimeError("Real fixture tool did not start: "+str(observed[-10:]))

    def release_work(tid, turn, ident):
        rpc.send(
            {
                "id": ident,
                "result": {"success": True, "contentItems": [{"type": "inputText", "text": "OK"}]},
            }
        )
        until(lambda: (tid, turn) in owner.work.reducer.closed)

    results = {}
    user_seed = dict(user="旧问提到了北京和天气", assistant="上海在下雨。", id="seed")
    owner.history = [user_seed]
    owner.save_history()
    try:
        for source in dict.fromkeys(args.sources):
            for attempt in range(2):
                try:
                    tid,tr,request_id=hold_work()
                    break
                except RuntimeError as err:
                    print(source,type(err).__name__,str(err),flush=True)
                    if attempt: raise
            started = time.monotonic()
            before_rows = len(owner.history)
            cfg.update(chatSource=source, whisperSource="inherit", persona=block, blockedWords="地名，天气")
            fixture.guard = True
            spoken.clear()
            deltas.clear()
            weather.clear()
            displays.clear()
            owner.settings.request_models(source)
            until(lambda: owner.settings.model_status.text().startswith("已连接"))
            cfg.update(chatImages=False,chatActions=False)
            text = chat("奥斯陆和北京明天的天气怎么样？")
            assert text and not owner.card.portrait.isVisible() and not owner.history[-1].get("picture")
            cfg.update(chatImages=True,chatActions=True)
            pics = QMenu()
            owner.fill_menu(pics)
            menu_actions = pics.actions()
            sub = next(a.menu() for a in menu_actions if a.text() == "配图")
            choices=[a for a in sub.actions() if a.data()]
            assert len(choices) == 10 and all(not a.icon().isNull() and a.text() for a in choices)
            selected = choices[3]
            selected.trigger()
            until(lambda: owner.cancel is None)
            picture = owner.interaction.get("picture")
            assert picture and owner.card.portrait.isVisible()
            chat("刚才那张图再给我看看")
            assert owner.history[-1]["picture"] == picture and owner.card.portrait.isVisible()
            chat("", whisper=True, mode="dream")
            chat("", whisper=True, mode="whisper")
            assert not weather and not deltas and all(Rules(cfg).allows(s) for s in spoken + displays)
            assert all(Rules(cfg).allows(r["assistant"]) for r in owner.history[before_rows:])
            guarded_voices = len(spoken)
            owner.card.close_card()
            owner.perform("提裙行骑士礼")
            # Beats are suppressed during real work. Explicit named actions still play.
            chat("给我行个礼")
            assert owner.history[-1]["clip"] == "提裙行骑士礼"
            chat("刚才那个再来一次")
            assert owner.history[-1]["clip"] == "提裙行骑士礼"
            assert all(Rules(cfg).allows(s) for s in spoken + displays)
            cfg.update(persona="你是纸船，请用中文回答。", blockedWords="", weatherEnabled=False)
            fixture.guard = False
            deltas.clear()
            before = len(owner.history)
            owner.chat("编一段有十句话的折纸故事。", None)
            until(lambda: bool(deltas))
            owner.card.stop.click()
            until(lambda: owner.worker is None or not owner.worker.is_alive())
            assert len(owner.history) == before and owner.cancel is None
            if owner.work.last.get("thread") != tid or owner.work.last["state"] != "working":
                raise AssertionError(dict(route=source, held_s=round(time.monotonic()-started, 2),
                                          same_root=owner.work.last.get("thread") == tid,
                                          painted_state=owner.work.last.get("state"),
                                          root_closed=(tid,tr) in owner.work.reducer.closed))
            assert not any(r["role"] == "pet" for r in owner.work.ledger.turns.values())
            release_work(tid, tr, request_id)
            results[source] = dict(
                real_work_active=True,work_task_provider="local Responses fixture",
                guarded_bubble_history_voice=True,
                guarded_utterances=guarded_voices,
                blocked_stream_leaks=0,
                plain_text_default=True,
                selected_picture=picture,
                picture_replay=True,
                action_replay=True,
                interrupted_after_delta=True,
                model_connection=True,
            )
            args.out.write_text(json.dumps(results, indent=2), encoding="utf8")
            cfg["weatherEnabled"] = True
        cfg.update(chatSource="codex", whisperSource="api", persona=block, weatherEnabled=True)
        fixture.guard = True
        assert route(cfg, False)[0] == "codex" and route(cfg, True)[0] == "api"
        chat("", whisper=True, picture="happy-1")
        assert owner.interaction["picture"] == "happy-1"
        save_key(origin, "synthetic-test-key")
        assert get_key(origin) == "synthetic-test-key"
        save_key(origin, "")
        assert get_key(origin) == ""
        assert not (owner.cfgfile.exists() and b"synthetic-test-key" in owner.cfgfile.read_bytes())
        cfg["weatherEnabled"] = False
        owner.card.close_card()
        owner.last_cue = 0
        owner.perform("提裙行骑士礼")
        until(lambda: owner.card.mode == "cue", 5)
        assert Rules(cfg).allows(owner.card.body.text())
        roots = owner.work.ledger.view()["options"]
        assert len(roots) == len(set(args.sources)), len(roots)
        measured_routes = {
            label + " · " + source
            for label in ("聊天", "碎碎念")
            for source in args.sources
        }
        assert measured_routes.issubset(owner.work.ledger.pet), tuple(owner.work.ledger.pet)
        settings = owner.folder / "config.json"
        owner.setting("persona", "合成档案A")
        assert read(settings, {})["persona"] == "合成档案A"
        other = Companion("other-routes", QLocalServer())
        assert other.history == [] and other.config["persona"] != owner.config["persona"]
        other.shutdown()
        results["shared"] = dict(
            transient_model_failures=failures, gallery_thumbnails=10,
            independent_sources=True,
            cue_checked=True,
            credential_roundtrip=True,
            separate_pet_meters=len(measured_routes),
            work_roots_excluding_all_pet_calls=len(roots),
            persisted_history_rounds=len(read(owner.role_folder / "history.json", [])),
            isolated_profile=True,
            windows_gazetteer_terms=sum(
                len(x) for x in __import__("dialogue").windows_places().values()
            ),
        )
        args.out.write_text(json.dumps(results, indent=2), encoding="utf8")
        print(json.dumps(results), flush=True)
    finally:
        fixture.shutdown()
        fixture.server_close()
        rpc.close()
        owner.shutdown()
        for widget in application.topLevelWidgets():
            widget.hide()
