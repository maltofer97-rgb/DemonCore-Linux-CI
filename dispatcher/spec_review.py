"""Versioned specification-review policy, distinct from candidate review."""
import hashlib
import json

VERSION=2
# Exact verified prior negative decision. This is a new specification review, never a
# replay of ambiguous inference or a conversion of NEEDS_EVIDENCE into approval.
OLD_A201="T16ea8be90eaef16c18c14b25"
OLD_A201_REPORT="ea859dd9b98605a795d0c6ffb8e87584ef4eee99b2cf70e9fe9d6172a4ba3ee0"
OLD_FINGERPRINT="54291fef1f8b5772ce379d6004b889666ad0baa8e1eaafbe174c6e6ea1c03815"
PHASE=(
    "PHASE 1 — SPECIFICATION ADMISSION ONLY. The candidate header does NOT exist yet; "
    "absence of its implementation, namespace declaration, or compiled candidate is expected, "
    "not missing evidence for this phase. Review the proposed signature, exact invariant, "
    "trusted test vectors and relevance to the independently fetched source. "
    "APPROVE permits only creation of the isolated original header and fixed tests in a sandbox. "
    "It does not approve any existing implementation, native gameplay modification, integration, "
    "license clearance for copying, deployment, or merge. PHASE 2 separately reviews the actual "
    "candidate after compilation and tests. Reject unsupported or redundant invariants and any "
    "genuine source, rights, safety or scope concern; never infer a confirmed native defect. "
    "Missing DB2 or runtime evidence prohibits native changes, not necessarily a bounded "
    "pure standalone predicate. An original mathematical predicate must not reproduce upstream code."
)
# Human-inspected supplemental facts at the exact pinned core revision, not model assertions.
D14=(
    "Supplemental native provenance inspected at core 4cf91b4806e285ab14d3053de13282783addf01f: "
    "root LICENSE blob f288702d2fa16d3cdf0035b15a9fcbc552cd88e7 lines 1–3 declares GPL v3. "
    "spell_mage.cpp blob 7e3cd9086c91dbd3ec6eeecf4d34064bffc6d887 lines 1–16 and "
    "spell_warrior.cpp blob 07661ea838359e6ccbe847033989634347f6894b lines 1–16 and "
    "spell_dh.cpp blob d76214e073803434367afd27672e86775bc0ff5e lines 1–16 carry "
    "TrinityCore copyright and GPL v2-or-later notices. These facts do not certify every "
    "file or grant redistribution clearance; some other core headers assert reserved rights. "
    "No upstream code is to be copied into the proposed original mathematical predicate. "
    "The target repository has no root LICENSE at the inspected main revision; "
    "do not claim distribution compatibility for integrated donor/native code."
)
INDEX=(
    "A201 additional native evidence: SpellInfo.h blob 92af0bc03c76dfe0b58180500a48c12988cef2d8 "
    "lines 667–669 declares a fixed MAX_SPELL_EFFECTS pointer array, NullEffect and EffectsMap; "
    "lines 694–697 declare GetEffect. SpellInfo.cpp blob 376146e30e321493d4e8b2575d41ec248c9492fd "
    "lines 1361–1384 uses EffectMask and difficulty masks before returning Effects[effect]; "
    "the excerpt has no initial explicit effect bounds check. Arcane Barrage uses constant EFFECT_1. "
    "A generic index guard is not a pointer-validity proof and does not establish a crash or a "
    "change to the native accessor. No SpellInfo value or retail formula is assumed."
)
DEBIT=(
    "A202 additional native evidence: Unit.h blob a564dd9ea24aef5959311ab0fc64bcca46258562 "
    "lines 1276–1297 declares signed int32 GetPower and ModifyPower. Unit.cpp blob "
    "c554d3db82aec369312b7de7e70121dc08e850c1 lines 15775–15816 computes signed dVal + curPower "
    "and clamps to zero or maximum; Arcane Barrage subtracts its current arcane charges. "
    "No demonstrated unsigned underflow in this native cast. The unsigned standalone debit "
    "predicate is only a possible boundary invariant for future explicit nonnegative resource "
    "contracts, not a replacement for ModifyPower or evidence of the game's resource formula. "
    "If its practical relevance is not evidenced, NEEDS_EVIDENCE is correct."
)
def text(t):
    result=PHASE
    d=t.get("generated",{})
    if d.get("evidence_sha256")==OLD_FINGERPRINT and t["id"] in ("A201","A202"):
        result+="\n"+D14+"\n"+(INDEX if t["id"]=="A201" else DEBIT)
    return result

def digest(t):
    return hashlib.sha256(text(t).encode()).hexdigest()

def allow_migration(state,old):
    # Only the exact completed, immutable, reviewed negative A201 from the old protocol.
    if old.get("id")!=OLD_A201 or old.get("state")!="reviewed" or old.get("approved_contract") or old.get("report_sha256")!=OLD_A201_REPORT:
        return False
    if old.get("task",{}).get("evidence")!={"contract":"A201","fingerprint":OLD_FINGERPRINT}:return False
    p=state/"dispatcher/triage-results"/(OLD_A201+".md")
    if not p.is_file() or p.is_symlink() or not 0<p.stat().st_size<=64000:return False
    raw=p.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=OLD_A201_REPORT:return False
    try:d=json.loads(raw)
    except ValueError:return False
    return d.get("decision")=="NEEDS_EVIDENCE" and d.get("contract")==""
