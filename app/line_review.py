"""What an inspector sees for one lab line: one status and one plain sentence (13 Dec 2026).

Why a separate module: the sentence must be built only from facts the line already has (the lab code, the
proposed sample, how well the description matches, the linker's flags), so every template can be tested on its
own. Technical text (scores, rules/AI, AI errors) goes into `debug`, shown only in the team's debug mode.

Statuses, the same everywhere: approved, to_review, needs_check, no_match, rejected, withdrawn.
"to_review" is an open line with a proposal and nothing that disagrees. Every line still needs the inspector's
click: nothing is approved automatically.
"""
import re
from typing import Dict, List, Optional, Tuple

from ai.james_ai.linker import Sample, alias_key, code_parts, id_key, score, std_prefix

MATCHES, PARTLY = 0.5, 0.2          # description agreement: the linker's own threshold for "agrees" is 0.5

SOURCE_LABEL = {"rules": "rules", "both": "rules and AI agree", "ai": "AI only", "disagree": "rules and AI disagree",
                "guard": "guard: sample used twice", "rules (ai unusable)": "rules (AI not used)"}


def flag_kinds(flags: str) -> List[str]:
    """'row:5:conflict,row:5:unknown' -> ['conflict', 'unknown']."""
    return [f.rsplit(":", 1)[-1] for f in (flags or "").split(",") if f.strip()]


def notation(raw: str, code: str) -> str:
    """How the lab wrote the code: exact, normalised (case, spaces, zeros), older (an older prefix), other, none."""
    if not raw:
        return "none"
    if raw == code:
        return "exact"
    if id_key(raw) == id_key(code):
        return "normalised"
    if alias_key(raw) and alias_key(raw) == alias_key(code):
        return "older"
    return "other"


def agreement(value: float) -> str:
    return "matches" if value >= MATCHES else "only partly matches" if value >= PARTLY else "does not match"


def _best(desc: str, register: List[Sample], skip: Optional[str] = None) -> List[Tuple[str, float]]:
    return sorted(((s.id, score(desc, s.text)) for s in register if s.id != skip), key=lambda x: -x[1])


def _by_code(raw: str, register: List[Sample]) -> Optional[Sample]:
    """The registered sample the lab's code points to, by exact, normalised or older notation."""
    if not raw:
        return None
    return next((s for s in register if s.id == raw), None) or \
        next((s for s in register if id_key(s.id) == id_key(raw)), None) or \
        next((s for s in register if alias_key(raw) and alias_key(s.id) == alias_key(raw)), None)


def why(raw: str, sample: Optional[Sample], kinds: List[str], desc: str, register: List[Sample]) -> str:
    """One sentence for the inspector, from facts only. `sample` is the proposed sample (or None)."""
    text = _why(raw, sample, kinds, desc, register)
    if "several_tests" in kinds and sample is not None:     # Rolf, 17 Dec 2026: Pb, Cd, Cr, Cr(VI) of one paint
        text += f" This is one of several tests of {sample.id} on this report; each line needs its own decision."
    return text


def _why(raw: str, sample: Optional[Sample], kinds: List[str], desc: str, register: List[Sample]) -> str:
    pointed = _by_code(raw, register)
    if "empty_register" in kinds or not register:
        return "The sample register is empty: register the samples on Fieldwork first."
    if "duplicate" in kinds and pointed:
        return f"Several lab lines point to {pointed.id}. Choose which line belongs to it."
    if ("conflict" in kinds or "prefix_conflict" in kinds) and pointed:
        other = _best(desc, register, skip=pointed.id)
        fits = f" fits {other[0][0]} better" if other and other[0][1] >= PARTLY else " does not fit it"
        tail = (f" {pointed.id} and {other[0][0]} differ only by prefix, so the lab may have mixed up two tests."
                if "prefix_conflict" in kinds and other else "")
        return f"The code points to {pointed.id}, but the description{fits}.{tail} Ask the lab which sample this is."
    if sample is None:
        if not raw:
            top = _best(desc, register)
            if "ambiguous" in kinds and len(top) > 1:
                return f"This line has no sample code, and {top[0][0]} and {top[1][0]} fit the description equally."
            return "This line has no sample code, and no sample clearly fits the description."
        if "collision" in kinds:
            top = _best(desc, register)
            return f"The lab code {raw} is not in the sample register. The description fits {top[0][0]}, which is already linked to another line."
        return f"The lab code {raw} is not in the sample register."
    fit = agreement(score(desc, sample.text))
    way = notation(raw, sample.id)
    check = "" if fit == "matches" else " Check that this is the right sample."
    if way == "exact":
        return f"The code matches {sample.id}" + (", and the description matches." if fit == "matches"
                                                   else f", but the description {fit}.{check}")
    if way in ("normalised", "older"):
        how = " (older notation)" if way == "older" else ""
        join = ", and the description matches." if fit == "matches" else f", but the description {fit}.{check}"
        return f"The lab wrote {raw}{how}. The register has {sample.id}{join}"
    if way == "none":
        return f"This line has no sample code. The description {fit} {sample.id}; check that this is the right sample."
    return f"The lab code {raw} is not in the sample register. The description {fit} {sample.id}; check that this is the right sample."


def status(decision: Optional[dict], sample: Optional[Sample], raw: str, desc: str, confidence: Optional[str],
           source: str, certificate: str, findings: List[dict]) -> str:
    if decision:
        if decision["state"] in ("approved", "corrected"):
            return "approved"
        return "withdrawn" if (decision.get("note") or "").startswith("withdrawn") else "rejected"
    if sample is None:
        return "no_match"
    off = (notation(raw, sample.id) != "exact" or score(desc, sample.text) < MATCHES or not certificate
           or confidence != "high" or source in ("ai", "disagree", "guard")
           or any(f.get("status") == "unknown" for f in findings))
    return "needs_check" if off else "to_review"


def debug(reason: str, source: str, method: str, confidence: Optional[str], kinds: List[str],
          sample: Optional[Sample], desc: str) -> Dict[str, str]:
    """Technical facts for the team's debug mode only."""
    out = {"Linker and AI reason": reason or "–", "Decided by": SOURCE_LABEL.get(source, source),
           "Method": method or "–", "Confidence": confidence or "–", "Linker flags": ", ".join(kinds) or "–"}
    if sample is not None:
        out["Description score"] = f"{round(score(desc, sample.text) * 100)}%"
    m = re.search(r"AI not used: ([^.]+(?:\.[^ ][^.]*)*)", reason or "")
    if m:
        out["AI step"] = m.group(1)
    return out
