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
        payload={"model":"minimax-m3","messages":[{"role":"system","content":"Return exactly one complete JSON object. No Markdown, analysis, commentary or tool calls in the final answer."},{"role":"user","content":prompt}],"max_tokens":1024,"stream":False,"response_format":{"type":"json_object"}}
        req=urllib.request.Request("https://opencode.ai/inference/go/openai/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+key,"Content-Type":"application/json","Accept":"application/json","User-Agent":"DemonCore-Sentinel-Protocol/1.1","x-opencode-session":"demoncore-sentinel-"+os.environ.get("GITHUB_RUN_ID","local")})
        with opener.open(req,timeout=55) as response:
            raw=response.read(256001)
        if len(raw)>256000: raise ValueError("Response too large")
        r=json.loads(raw)
        usage=r["usage"]
        if usage["opencode"]["billing_source"]!="go-plus" or type(usage["cost"]) not in (int,float) or usage["cost"]!=0:
            raise ValueError("Unexpected billing source or cost")
        print("GO billing verified: go-plus cost=0",flush=True)
        choices=r["choices"]
        if len(choices)!=1 or choices[0]["finish_reason"]!="stop": raise ValueError("Incomplete answer")
        message=choices[0]["message"]
        if message.get("tool_calls") or message.get("function_call"): raise ValueError("Unexpected tool call")
        answer=message["content"]
        if not isinstance(answer,str) or not 0<len(answer)<=16000 or key in answer: raise ValueError("Invalid answer")
    finally:
        after=quota(key)
        if any(after[w]<before[w] for w in before): raise ValueError("Quota attribution uncertain")
    return answer
