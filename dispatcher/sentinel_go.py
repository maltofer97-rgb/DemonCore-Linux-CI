"""Bounded Go-only transport for every agent; no tools, retries or fallbacks."""
import json
import os
import urllib.request

MODELS={"glm-5.3","deepseek-v4.1-flash","mimo-v2.6-flash","minimax-m3"}

def call_agent(key,model,prompt,quota,structured=False):
    if model not in MODELS or (structured and model!="minimax-m3"): raise ValueError("Unapproved model")
    if not key or not isinstance(prompt,str) or not 0<len(prompt)<=48000: raise ValueError("Invalid request")
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs): return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    before=quota(key)
    try:
        native=model=="minimax-m3"
        system="Return only the requested final answer. No tools or unrelated commentary."
        if structured: system="Return exactly one complete JSON object. No Markdown, analysis, commentary or tool calls in the final answer."
        payload={"model":model,"messages":[{"role":"user","content":prompt}],"max_tokens":2048 if structured else 8192,"stream":False}
        headers={"Authorization":"Bearer "+key,"Content-Type":"application/json","Accept":"application/json","User-Agent":"DemonCore-Sentinel-Protocol/1.2","x-opencode-session":"demoncore-agent-"+os.environ.get("GITHUB_RUN_ID","local")+"-"+model}
        if native:
            payload["system"]=system;headers["anthropic-version"]="2023-06-01"
            endpoint="/anthropic/v1/messages"
        else:
            payload["messages"].insert(0,{"role":"system","content":system})
            endpoint="/openai/v1/chat/completions"
        req=urllib.request.Request("https://opencode.ai/inference/go"+endpoint,data=json.dumps(payload).encode(),headers=headers)
        with opener.open(req,timeout=150 if model=="mimo-v2.6-flash" else 90) as response:
            raw=response.read(256001)
        if len(raw)>256000: raise ValueError("Response too large")
        r=json.loads(raw)
        usage=r["usage"]
        if usage["opencode"]["billing_source"]!="go-plus" or type(usage["cost"]) not in (int,float) or usage["cost"]!=0:
            raise ValueError("Unexpected billing source or cost")
        print("GO billing verified: go-plus cost=0",flush=True)
        if native:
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
        else:
            choices=r["choices"]
            if len(choices)!=1 or choices[0]["finish_reason"]!="stop": raise ValueError("Incomplete answer")
            message=choices[0]["message"]
            if message.get("tool_calls") or message.get("function_call"): raise ValueError("Unexpected tool call")
            answer=message["content"]
        if not isinstance(answer,str) or not 0<len(answer)<=16000 or key in answer: raise ValueError("Invalid answer")
    finally:
        after=quota(key)
        if any(after[w]<before[w] for w in before): raise ValueError("Quota attribution uncertain")
    return answer.strip()

def structured_call(key,prompt,quota):
    return call_agent(key,"minimax-m3",prompt,quota,structured=True)
