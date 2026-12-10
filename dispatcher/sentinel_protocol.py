"""Strict Sentinel protocol; one optional whole-document JSON fence, never search for a substring."""
import json
import re

def parse_decision(answer, allowed):
    if not isinstance(answer,str) or not 0<len(answer)<=16000: raise ValueError("Invalid response length")
    text=answer.strip(" \t\r\n")
    fence=re.fullmatch(r"```(?:json)?[ \t]*\r?\n([\s\S]+)\r?\n```",text)
    if fence: text=fence.group(1)
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d: raise ValueError("Duplicate JSON field")
            d[k]=v
        return d
    def reject_constant(value): raise ValueError("Non-JSON constant")
    d=json.loads(text,object_pairs_hook=unique,parse_constant=reject_constant)
    if not isinstance(d,dict) or set(d)!={"decision","contract","reason"}: raise ValueError("Invalid schema")
    if not all(isinstance(d[k],str) for k in d): raise ValueError("Invalid field type")
    if not 1<=len(d["reason"].strip())<=2000 or any(ord(c)<32 or 0xd800<=ord(c)<=0xdfff for c in d["reason"]): raise ValueError("Invalid reason")
    if d["decision"]=="APPROVE" and d["contract"] in allowed: return d
    if d["decision"]=="NEEDS_EVIDENCE" and d["contract"]=="": return d
    raise ValueError("Invalid decision or contract")
