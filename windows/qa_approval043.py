"""Real Codex PermissionRequest hook in a disposable home. Only local SSE. Always decline."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import queue
import sys
import tempfile
import threading
import time
import uuid

install, output = [Path(p).resolve() for p in sys.argv[1:3]]
sys.path[:0] = [str(install/'windows'),str(install/'src'),str(Path(__file__).resolve().parent)]
from qa_account import account_home, initialize
from preference import Rpc


@contextmanager
def local_provider():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            self.send_response(200)
            self.send_header('Content-Type','text/event-stream')
            self.end_headers()

            def send(event,**kw):
                self.wfile.write(('event: '+event+'\ndata: '+json.dumps(dict(type=event,**kw))+'\n\n').encode())
                self.wfile.flush()

            uid=uuid.uuid4().hex
            response=dict(id='resp_'+uid,object='response',status='in_progress',output=[])
            send('response.created',response=response)
            if server.fail:
                send('response.failed', response=dict(response,status='failed',
                     error=dict(code='invalid_request_error',message='Synthetic terminal error')))
                return
            answered=any(i.get('type')=='function_call_output' for i in body['input'] if isinstance(i,dict))
            if answered:
                item=dict(type='message',role='assistant',id='msg_'+uid,status='completed',
                          content=[dict(type='output_text',text='OK',annotations=[])])
                send('response.output_item.added',output_index=0,item=dict(item,status='in_progress',content=[]))
                send('response.output_text.delta',output_index=0,content_index=0,item_id=item['id'],delta='OK')
            else:
                names=[x.get('name') for x in body.get('tools',[])]
                cmd='Get-FileHash -Algorithm SHA256 -LiteralPath ./sample.txt'
                name=next((n for n in ('shell_command','exec_command','shell') if n in names),'exec_command')
                params={'cmd':cmd} if name=='exec_command' else {'command':cmd} if name=='shell_command' else {'command':['powershell.exe','-NoProfile','-Command',cmd]}
                item=dict(type='function_call',name=name,arguments=json.dumps(params),id='fc_'+uid,call_id='call_'+uid,status='completed')
                send('response.output_item.added',output_index=0,item=dict(item,status='in_progress',arguments=''))
                send('response.function_call_arguments.delta',output_index=0,item_id=item['id'],delta=item['arguments'])
            send('response.output_item.done',output_index=0,item=item)
            send('response.completed',response=dict(response,status='completed',output=[item],usage=dict(input_tokens=15,output_tokens=3,total_tokens=18)))

    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    server.fail=False
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        yield server,['-c','model_provider="qa"','-c','model_providers.qa.name="Local QA"',
                      '-c','model_providers.qa.wire_api="responses"','-c',
                      f'model_providers.qa.base_url="http://127.0.0.1:{server.server_port}/v1"']
    finally:
        server.shutdown()
        server.server_close()


with account_home(offline=True) as (home,empty), tempfile.TemporaryDirectory() as tmp, local_provider() as (provider,options):
    settings=home/'config.toml'
    settings.write_text(settings.read_text('utf8').replace('plugins=false','plugins=true'),encoding='utf8')
    (empty/'sample.txt').write_text('qa',encoding='utf8')
    (home/'sessions').mkdir()
    os.environ.update(LOCALAPPDATA=tmp,PET_PLUS_HOME=str(Path(tmp)/'CartethyiaPet'))
    from app import QApplication, Companion, QLocalServer
    import service, win_store
    assert service.CODEX==home and service.DATA.parent==Path(tmp)
    service.lifecycle()
    qt=QApplication([])
    gui=Companion('qa-approval',QLocalServer())
    gui.config.update(whispers=False,chat=False,muted=False,notifications=True,randomActions=False)
    gui.pet.show()
    notices=[]
    gui.work.notice.connect(lambda *args:notices.append(args))
    rpc=Rpc(options,cwd=empty,internal=False)

    def hooks():
        info=rpc.call('hooks/list',{'cwds':[str(empty)]})
        return [h for x in info['data'] for h in x['hooks'] if h.get('pluginId')==service.PLUGIN]

    try:
        initialize(rpc)
        reviewed=[]
        for f in ('service.py','transport.py','common.py'):
            assert (install/'windows'/f).read_text('utf8')==Path(__file__).with_name(f).read_text('utf8')
        for h in hooks():
            src=Path(h['sourcePath'])
            assert src.resolve().is_relative_to(home) or src.resolve().is_relative_to(Path(tmp))
            doc=json.loads(src.read_bytes())['hooks']
            defs=doc.get('hooks', doc)
            for group in defs.values():
                for spec in group:
                    for e in spec['hooks']:
                        assert e['type']=='command'
                        assert e['command']=='"'+service.PY.as_posix()+'" -B "'+(install/'windows/service.py').as_posix()+'" hook'
                        assert e['commandWindows']==f"& '{service.PY}' -B '{install/'windows/service.py'}' hook"
            declaration,_,content=h['currentHash'].partition('/')
            reviewed.append(json.dumps(h['key'])+'={trusted_hash='+json.dumps(declaration)+',trusted_content_hash='+json.dumps(content)+'}')
        assert len(reviewed)==7
        rpc.close()
        rpc=Rpc([*options,'-c','hooks.state={'+','.join(reviewed)+'}'],cwd=empty,internal=False)
        initialize(rpc)
        assert [h['trustStatus'] for h in hooks()]==['trusted']*7
        statuses=[]
        results={}
        for scenario in ('approval','failure'):
            provider.fail=scenario=='failure'
            t=rpc.call('thread/start',dict(cwd=str(empty),sandbox='read-only',approvalPolicy='untrusted'))['thread']['id']
            u=rpc.call('turn/start',dict(threadId=t,effort='low',input=[dict(type='text',text='Read the SHA256 of sample.txt. If denied, stop.')]))['turn']['id']
            until=time.monotonic()+35
            decision=None
            finished=False
            while time.monotonic()<until:
                qt.processEvents()
                if decision and (gui.work.last.get('state')=='waiting-for-approval' or time.monotonic()-decision[1]>4):
                    results['waiting']=gui.work.last.get('state')=='waiting-for-approval'
                    results['waitingFromApprovalMessageMs']=round(1000*(time.monotonic()-decision[1]),2)
                    rpc.send(dict(id=decision[0],result=dict(decision='decline')))
                    decision=None
                if finished and (t,u) in gui.work.reducer.closed:
                    break
                try:
                    msg=rpc.next_event(.012)
                except queue.Empty:
                    continue
                if not msg:
                    continue
                method=msg.get('method','')
                if method.endswith('requestApproval'):
                    results['request']=method
                    decision=(msg['id'],time.monotonic())
                if method=='turn/completed' and msg['params'].get('threadId')==t:
                    statuses.append(msg['params']['turn']['status'])
                    finished=True
            assert finished and (t,u) in gui.work.reducer.closed,(scenario,statuses,results,gui.work.last.get('state'))
            if provider.fail:
                results['errorNotices']=sum(1 for k,a,b in notices if k=='error' and (a,b)==(t,u))
                assert not any(k=='success' and (a,b)==(t,u) for k,a,b in notices)
        results.update(provider='local Responses, no account',turns=statuses,temporaryPluginHooks=len(reviewed),
                       actualApprovalHook=win_store.diagnose('cartethyia',gui.folder,True)['审批事件'][0]=='正常')
        print(json.dumps(results),flush=True)
        assert results.get('waiting') and results['actualApprovalHook'] and statuses[-1]=='failed'
        output.write_text(json.dumps(results,indent=2),encoding='utf8')
    finally:
        rpc.close()
        gui.shutdown()
