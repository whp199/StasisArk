"""A pretend claude, codex or agy: `python standin.py KIND [args]`. The environment's SCENE says what goes wrong."""
import json, os, sys, time, threading
KIND, SCENE = sys.argv[1], os.environ.get("SCENE", "fine")
LOG = os.environ.get("TURNLOG")
def out(m): sys.stdout.write(json.dumps(m) + "\n"); sys.stdout.flush()
def raw(b): sys.stdout.buffer.write(b); sys.stdout.buffer.flush()
def note(w):
    if LOG: open(LOG, "a").write(f"{time.time():.2f} {w}\n")
def lines():
    for l in sys.stdin:
        try: yield json.loads(l)
        except ValueError: pass
note("started")
turns = 0

def odd(where):
    """The troubles every dialect knows."""
    if SCENE == f"dies {where}": sys.stderr.write("panic: ran out of oil\n"); sys.stderr.flush(); os._exit(3)
    if SCENE == f"hangs {where}": time.sleep(3600)
    if SCENE == f"nonsense {where}": raw(b"\x00\xff\xfe{]{{{ not json \n" * 200 + b'"a string"\n[1,2]\nnull\n42\n' + b'{"type": null, "method": null}\n')
    if SCENE == f"deaf {where}": sys.stdin.close(); os.close(0)

if KIND == "claude":
    def answer(m, r): out({"type": "control_response", "response": {"subtype": "success", "request_id": m["request_id"], "response": r}})
    def ev(e): out({"type": "stream_event", "event": e, "parent_tool_use_id": None, "session_id": "s"})
    for m in lines():
        if m["type"] == "control_request":
            s = m["request"]["subtype"]; note(s)
            if s == "initialize": answer(m, {"account": {"subscriptionType": "max", "tokenSource": "x"}})
            elif s == "mcp_status": answer(m, {"mcpServers": [{"name": "ark", "status": "connected"}]})
            elif s == "interrupt": answer(m, {}); out({"type": "result", "subtype": "success", "is_error": True, "terminal_reason": "aborted_streaming"})
            else: answer(m, {})
        elif m["type"] == "user":
            turns += 1; note("turn"); odd("before the turn")
            out({"type": "command_lifecycle", "state": "started", "command_uuid": m["uuid"]})
            out({**m, "isReplay": True})
            out({"type": "system", "subtype": "init", "model": "opus", "session_id": "s"})
            if SCENE == "unknown message": out({"type": "brand_new", "payload": [1, 2]}); out({"type": "system", "subtype": "brand_new"}); ev({"type": "brand_new_event", "delta": {"type": "new_delta", "x": 1}})
            if SCENE == "event without event": out({"type": "stream_event", "parent_tool_use_id": None, "events": []})
            if SCENE == "event without type": out({"type": "stream_event", "event": {"kind": "x"}})
            if SCENE == "quota as text": out({"type": "rate_limit_event", "rate_limit_info": {"unifiedWindows": [{"name": "five_hour", "utilization": .2}]}})
            ev({"type": "message_start", "message": {"usage": {"input_tokens": 10}}}); ev({"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Good "}})
            odd("in the middle")
            if SCENE == "words as one string": out({"type": "assistant", "message": {"model": "opus", "content": "Good morning."}})
            elif SCENE == "asks and dies":
                out({"type": "control_request", "request_id": "q1", "request": {"subtype": "can_use_tool"}}); sys.stderr.write("panic\n"); sys.stderr.flush(); os._exit(3)
            elif SCENE == "asks and shuts its ears":
                os.close(0); out({"type": "control_request", "request_id": "q1", "request": {"subtype": "can_use_tool"}}); time.sleep(3600)
            else: out({"type": "assistant", "message": {"model": "opus", "content": [{"type": "text", "text": "Good morning."}]}, "parent_tool_use_id": None})
            if SCENE.startswith("dies with a tool") or SCENE.startswith("hangs with a tool"):
                out({"type": "assistant", "message": {"model": "opus", "content": [{"type": "tool_use", "id": "t1", "name": "mcp__ark__look_around", "input": {}}]}})
                if SCENE.startswith("dies"): os._exit(3)
                time.sleep(3600)
            if SCENE == "result never": continue
            r = {"type": "result", "subtype": "success", "is_error": False, "usage": {"input_tokens": 10, "output_tokens": 3}, "result": "Good morning."}
            if SCENE == "signed out": r |= {"is_error": True, "api_error_status": 401}
            if SCENE == "result null": r = {"type": "result", "usage": None, "modelUsage": None, "is_error": None}
            out(r)
            if SCENE == "result twice": out(r); out(r)

elif KIND == "codex":
    n = 0
    def tell(method, **p): out({"jsonrpc": "2.0", "method": method, "params": p})
    for m in lines():
        method, id = m.get("method"), m.get("id"); note(method)
        if method == "initialize": out({"id": id, "result": {}})
        elif method == "account/read": out({"id": id, "result": {"account": {"type": "x"}}})
        elif method in ("thread/start", "thread/resume"): out({"id": id, "result": {"thread": {"id": "th"}}})
        elif method == "turn/interrupt": out({"id": id, "result": {}}); tell("turn/completed", threadId="th", turn={"id": f"u{n}", "status": "interrupted"})
        elif method == "turn/start":
            n += 1; t = f"u{n}"; note("turn"); odd("before the turn")
            if SCENE == "never says yes": tell("turn/started", turn={"id": t}); continue
            out({"id": id, "result": {"turn": {"id": t}}}); tell("turn/started", turn={"id": t})
            if SCENE == "unknown message": tell("brand/new", turnId=t, x=1); tell("item/started", turnId=t, item={"type": "brandNew", "id": "z"}); tell("item/completed", turnId=t, item={"type": "brandNew", "id": "z"})
            if SCENE == "item without type": tell("item/started", turnId=t, item={"kind": "agentMessage", "id": "z"})
            if SCENE == "limits null": tell("account/rateLimits/updated", rateLimits=None)
            if SCENE == "limits renamed": tell("account/rateLimits/updated", rateLimits={"primary": {"used": 3, "windowDurationMins": 300}})
            if SCENE == "usage renamed": tell("thread/tokenUsage/updated", turnId=t, tokenUsage={"last": {"total": 4}, "total": {"total": 4}})
            tell("item/agentMessage/delta", turnId=t, delta="Good "); odd("in the middle")
            if SCENE == "asks and dies": out({"jsonrpc": "2.0", "id": "q1", "method": "item/tool/requestUserInput", "params": {}}); sys.stderr.write("panic\n"); sys.stderr.flush(); os._exit(3)
            if SCENE == "asks and shuts its ears": os.close(0); out({"jsonrpc": "2.0", "id": "q1", "method": "item/tool/requestUserInput", "params": {}}); time.sleep(3600)
            if SCENE.startswith("dies with a tool") or SCENE.startswith("hangs with a tool"):
                tell("item/started", turnId=t, item={"type": "mcpToolCall", "id": "t1", "server": "ark", "tool": "look_around", "arguments": {}})
                if SCENE.startswith("dies"): os._exit(3)
                time.sleep(3600)
            tell("item/completed", turnId=t, item={"type": "agentMessage", "id": "m", "text": "Good morning."})
            if SCENE == "result never": continue
            done = {"id": t, "status": "completed"}
            if SCENE == "signed out": done = {"id": t, "status": "failed", "error": {"message": "x", "codexErrorInfo": "unauthorized"}}
            if SCENE == "new kind of trouble": done = {"id": t, "status": "failed", "error": {"message": "x", "codexErrorInfo": {"brandNew": "text"}}}
            tell("turn/completed", threadId="th", turn=done)
            if SCENE == "result twice": tell("turn/completed", threadId="th", turn=done)
        elif id is not None and method: out({"id": id, "result": {}})

elif KIND == "agy":
    if "usage" in sys.argv: print("{}"); sys.exit()
    held = []
    def up(**u): out({"jsonrpc": "2.0", "method": "session/update", "params": {"sessionId": "s", "update": u}})
    for m in lines():
        method, id = m.get("method"), m.get("id"); note(method)
        if method == "initialize": out({"jsonrpc": "2.0", "id": id, "result": {"protocolVersion": 1}})
        elif method in ("session/new", "session/resume"):
            r = {"sessionId": "s", "models": {"availableModels": [{"modelId": "gemini-4-neon-medium"}, {"modelId": "gemini-4-neon-low"}]}}
            if SCENE == "no models": r.pop("models")
            out({"jsonrpc": "2.0", "id": id, "result": r})
        elif method == "session/cancel":
            for i in held: out({"jsonrpc": "2.0", "id": i, "result": {"stopReason": "cancelled"}})
            held.clear()
        elif method == "session/prompt":
            turns += 1; note("turn"); odd("before the turn")
            if SCENE == "unknown message": out({"jsonrpc": "2.0", "method": "_brand/new", "params": {"x": 1}}); up(sessionUpdate="brand_new", x=1)
            if SCENE == "news without params": out({"jsonrpc": "2.0", "method": "_brand/new"})
            up(sessionUpdate="agent_message_chunk", messageId="m1", content={"type": "text", "text": "Good "}); odd("in the middle")
            if SCENE == "asks and dies": out({"jsonrpc": "2.0", "id": "q1", "method": "session/request_permission", "params": {}}); sys.stderr.write("panic\n"); sys.stderr.flush(); os._exit(3)
            if SCENE == "asks and shuts its ears": os.close(0); out({"jsonrpc": "2.0", "id": "q1", "method": "session/request_permission", "params": {}}); time.sleep(3600)
            up(sessionUpdate="agent_message_chunk", messageId="m1", content={"type": "text", "text": "morning."})
            if SCENE == "tool without a name": up(sessionUpdate="tool_call", toolCallId="t1", title="mcp_ark_look_around", kind="other", status="pending", rawInput={}); up(sessionUpdate="tool_call_update", toolCallId="t1", status="completed")
            if SCENE.startswith("dies with a tool") or SCENE.startswith("hangs with a tool"):
                up(sessionUpdate="tool_call", toolCallId="t1", name="mcp_ark_look_around", status="pending", rawInput={})
                if SCENE.startswith("dies"): os._exit(3)
                time.sleep(3600)
            if SCENE == "result never": held.append(id); continue
            if SCENE == "signed out": up(sessionUpdate="agent_message_chunk", messageId="m2", content={"type": "text", "text": "\n⚠ Error 401: authentication required"})
            out({"jsonrpc": "2.0", "id": id, "result": {"stopReason": "end_turn"}})
            if SCENE == "result twice": out({"jsonrpc": "2.0", "id": id, "result": {"stopReason": "end_turn"}})
        elif id is not None and method: out({"jsonrpc": "2.0", "id": id, "result": {}})
note("ended")
