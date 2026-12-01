"""A deterministic local Responses provider for genuine Codex tool/goal lifecycles."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import uuid

@contextmanager
def tool_provider(names):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def do_POST(self):
            body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert self.path.endswith("/responses")
            self.send_response(200)
            self.send_header("Content-Type","text/event-stream")
            self.end_headers()
            def event(kind,**values):
                doc=json.dumps(dict(type=kind,**values))
                self.wfile.write(f"event: {kind}\ndata: {doc}\n\n".encode())
                self.wfile.flush()
            tag=uuid.uuid4().hex
            response=dict(id="resp_"+tag,object="response",status="in_progress",output=[])
            event("response.created",response=response)
            answered=any(i.get("type")=="function_call_output" for i in body.get("input",[]) if isinstance(i,dict))
            if not answered:
                items=[dict(type="function_call",name=name,arguments="{}",id=f"fc_{tag}_{i}",call_id=f"call_{tag}_{i}",status="completed")
                       for i,name in enumerate(names)]
            else:
                items=[dict(type="message",id="msg_"+tag,role="assistant",content=[dict(type="output_text",text="OK",annotations=[])],status="completed")]
            for i,item in enumerate(items):
                initial=dict(item,status="in_progress")
                if answered: initial["content"]=[]
                else: initial["arguments"]=""
                event("response.output_item.added",output_index=i,item=initial)
                if answered:
                    event("response.output_text.delta",output_index=i,item_id=item["id"],content_index=0,delta="OK")
                else:
                    event("response.function_call_arguments.delta",output_index=i,item_id=item["id"],delta="{}")
                event("response.output_item.done",output_index=i,item=item)
            event("response.completed",response=dict(response,status="completed",output=items,usage=dict(input_tokens=12,output_tokens=4,total_tokens=16)))
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        yield ["-c",'model_provider="cart_qa"',"-c",'model_providers.cart_qa.name="Local QA"',
               "-c",'model_providers.cart_qa.wire_api="responses"',"-c",f'model_providers.cart_qa.base_url="http://127.0.0.1:{server.server_port}/v1"']
    finally:
        server.shutdown()
        server.server_close()
