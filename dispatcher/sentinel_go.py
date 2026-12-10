"""Structured Sentinel transport. No tools, retries, fallbacks or third-party CLI."""
import json
import os
import urllib.request

def structured_call(key,prompt,quota):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs): return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    before=quota(key)
    try:
        payload={"model":"minimax-m3","system":"Return exactly one complete JSON object. No Markdown, analysis, commentary or tool calls in the final answer.","messages":[{"role":"user","content":prompt}],"max_tokens":2048,"stream":False}
        req=urllib.request.Request("https://opencode.ai/inference/go/anthropic/v1/messages",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+key,"Content-Type":"application/json","Accept":"application/json","User-Agent":"DemonCore-Sentinel-Protocol/1.2","anthropic-version":"2023-06-01","x-opencode-session":"demoncore-sentinel-"+os.environ.get("GITHUB_RUN_ID","local")})
        with opener.open(req,timeout=55) as response:
            raw=response.read(256001)
        if len(raw)>256000: raise ValueError("Response too large")
        r=json.loads(raw)
        usage=r["usage"]
        if usage["opencode"]["billing_source"]!="go-plus" or type(usage["cost"]) not in (int,float) or usage["cost"]!=0:
            raise ValueError("Unexpected billing source or cost")
        print("GO billing verified: go-plus cost=0",flush=True)
        if r.get("type")!="message" or r.get("role")!="assistant" or r.get("stop_reason")!="end_turn": raise ValueError("Incomplete answer")
        blocks=r["content"]
        if not isinstance(blocks,list) or not blocks or len(blocks)>64: raise ValueError("Invalid content blocks")
        parts=[]
        for block in blocks:
            kind=block.get("type")
            if kind=="text" and isinstance(block.get("text"),str): parts.append(block["text"])
            elif kind in ("thinking","redacted_thinking"): continue
            else: raise ValueError("Unexpected content block")
        answer="".join(parts)
        print("Anthropic response: text_blocks="+str(len(parts)),flush=True)
        if not isinstance(answer,str) or not 0<len(answer)<=16000 or key in answer: raise ValueError("Invalid answer")
    finally:
        after=quota(key)
        if any(after[w]<before[w] for w in before): raise ValueError("Quota attribution uncertain")
    return answer
