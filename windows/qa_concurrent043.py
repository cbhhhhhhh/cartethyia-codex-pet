"""Two real Codex app-server root turns with local test responses, plus an interrupt."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import queue
import sys
import time

install, roles, out = [Path(arg).resolve() for arg in sys.argv[1:4]]
sys.path[:0] = [str(install/'windows'), str(install/'src'), str(Path(__file__).resolve().parent)]
from qa_account import account_home, initialize
from qa_loopback import tool_provider
from preference import Rpc

name = 'qa_wait_for_windows'
with account_home(offline=True) as (home, empty), TemporaryDirectory() as root, tool_provider([name]) as options:
    os.environ.update(LOCALAPPDATA=root, PET_PLUS_HOME=str(roles))
    (home/'sessions').mkdir()
    from app import QApplication, Companion, QLocalServer
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    owner = Companion('offline-concurrency-043', QLocalServer())
    owner.config.update(chat=False, whispers=False, muted=False, notifications=True,
                        randomActions=False, placement='desktop', hideFullscreen=False)
    owner.apply_placement()
    owner.pet.show()
    rpc = Rpc(options, cwd=empty, internal=False)
    notes = []
    calls = {}
    paints = []
    owner.work.notice.connect(lambda *args: notes.append(args))
    owner.pet.painted.connect(lambda s: paints.append((s, time.monotonic())))

    def wait(pred, seconds=20):
        end = time.monotonic()+seconds
        while time.monotonic()<end:
            app.processEvents()
            if pred():
                return
            try:
                msg = rpc.next_event(.006)
            except queue.Empty:
                continue
            if msg and msg.get('method') == 'item/tool/call':
                p = msg['params']
                assert p['tool'] == name
                calls[p['threadId'],p['turnId']] = msg['id']
        raise AssertionError((len(calls), owner.work.last.get('state'), [n[0] for n in notes], len(paints)))

    def begin():
        spec = dict(type='function', name=name, description='Read-only synthetic check.', deferLoading=False,
                    inputSchema={'type':'object','properties':{},'additionalProperties':False})
        t = rpc.call('thread/start', dict(cwd=str(empty), sandbox='read-only', approvalPolicy='never',
                                          dynamicTools=[spec]))['thread']['id']
        at = time.monotonic()
        u = rpc.call('turn/start', dict(threadId=t, effort='low',
                     input=[dict(type='text', text='Call the supplied check. Then reply OK.')]))['turn']['id']
        key = (t,u)
        wait(lambda:key in calls and key in owner.work.reducer.turns and
             owner.work.reducer.turns[key].tools)
        return key, at

    def answer(key):
        rpc.send(dict(id=calls[key], result=dict(success=True,contentItems=[dict(type='inputText',text='OK')])))

    def successes(key):
        return sum(1 for k,t,u in notes if k=='success' and (t,u)==key)

    try:
        initialize(rpc)
        first, at = begin()
        wait(lambda:any(s in ('working','thinking') and ts>=at for s,ts in paints))
        latency = min(ts-at for s,ts in paints if s in ('working','thinking') and ts>=at)
        second, _ = begin()
        assert first[0]!=second[0]
        owner.select_role('lily')
        assert all(k in owner.work.reducer.turns for k in [first,second])
        answer(second)
        wait(lambda:successes(second))
        assert owner.work.last['state']=='working' and first in owner.work.reducer.turns and successes(first)==0
        owner.select_role('cartethyia')
        answer(first)
        wait(lambda:successes(first) and owner.work.last['state']=='idle')
        last, _ = begin()
        rpc.call('turn/interrupt', dict(threadId=last[0], turnId=last[1]))
        wait(lambda:last in owner.work.reducer.closed and owner.work.last['state']=='idle')
        till = time.monotonic()+1.5
        wait(lambda:time.monotonic()>=till)
        counts = [successes(k) for k in [first,second,last]]
        assert counts == [1,1,0]
        report = dict(provider='local deterministic Responses with installed Codex app-server, no account',
                      realIndependentRoots=2, realTurns=len(calls), workingAfterSecondCompleted=True,
                      switchedToLilyAndBack=True, completionCounts=counts, realInterruptedIdle=True,
                      firstTaskStartRequestToPaintMs=round(1000*latency,2))
        out.write_text(json.dumps(report, indent=2),encoding='utf8')
        print(json.dumps(report))
    finally:
        rpc.close()
        owner.shutdown()
