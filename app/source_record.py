"""The Source Record (bronblad) the way Rolf's sample report shows it (R4, 1 Dec 2026).

Why a separate module: the bronbladen page and the export must show the same numbers, statuses and
proposed values. Everything here is plain functions on data the server already has, so it is easy to test.

- display_no: Rolf numbers every source once, 01, 02 ... A source number never changes in James (the log
  and every link use it), so an older "B01" is SHOWN as "01" instead of being renamed.
- status_of: confirmed, PCHM, not hazardous (every approved result below the threshold or not detected),
  or open (results the inspector still has to classify).
- proposed: what James fills in when the inspector left a field empty, taken only from approved results and
  the field registration. These are proposals: anything the inspector types wins.
"""
import json
import re
from pathlib import Path
from typing import Dict, List, Optional

from app.ihm import part_i_proposal

FIELDS = json.loads((Path(__file__).resolve().parent / "source_fields.json").read_text(encoding="utf-8"))
PCHM_ASSESSMENTS = ("PCHM", "not accessible")
LAB_METHOD = FIELDS["identification_methods"][0]          # "Material sampling and laboratory analysis"
NO_ACCESS_METHOD = FIELDS["identification_methods"][1]    # "Visual assessment; no safe access for sampling"
NEGATIVE_STATUS = "Not hazardous: below the threshold"


def display_no(source_no: Optional[str]) -> str:
    """'B01' -> '01', '7' -> '07', '12' -> '12'. A number without digits is shown as it is."""
    digits = re.findall(r"\d+", source_no or "")
    return str(int(digits[-1])).zfill(2) if digits else (source_no or "–")


def status_of(assessment: Optional[str], samples: List[dict], finds: List[dict],
              identification_status: Optional[str] = None) -> str:
    """'pchm', 'confirmed', 'negative' or 'open'.

    finds: the findings of the source's APPROVED lab lines (app.ihm.findings), each with a status
    above / at / below / unknown.
    """
    own = (identification_status or "").strip().lower()
    if assessment in PCHM_ASSESSMENTS or own.startswith("pchm"):
        return "pchm"
    not_sampled = bool(samples) and all(s.get("status") == "not sampled" for s in samples)
    if not_sampled and not finds and (own.startswith("confirmed") or assessment == "confirmed"):
        return "confirmed"            # the inspector confirmed it from equipment, markings or documents
    if not_sampled:
        return "pchm"                 # careful default: no lab result and no inspector's choice
    # 'info' (total chromium next to a chromium-6 result) is reported but never judged on its own (chunk B)
    statuses = [f["status"] for f in finds if f.get("key") and f["status"] != "info"]
    if any(s in ("above", "at") for s in statuses):
        return "confirmed"
    if statuses and all(s == "below" for s in statuses):
        return "negative"
    if statuses:
        return "open"
    if assessment == "confirmed" or (identification_status or "").strip().lower().startswith("confirmed"):
        return "confirmed"            # a source identified without a lab: documents, markings, equipment
    if assessment == "not hazardous":
        return "negative"
    return "open"


def substance_keys(finds: List[dict]) -> List[str]:
    return list(dict.fromkeys(f["key"] for f in finds if f.get("key") and f.get("status") in ("above", "at", "unknown")))


# How a source without a lab sample was identified, from its code family (RVL Sample Identification Key).
NO_SAMPLE_METHODS = {"EI": FIELDS["identification_methods"][2],   # "Equipment identification and review of ..."
                     "DR": FIELDS["identification_methods"][4]}   # "Documentary evidence"


def no_sample_method(samples: List[dict]) -> str:
    """EI and DR codes say how the source was identified; anything else is a visual assessment without access."""
    m = re.match(r"[A-Za-z]+", (samples[0].get("code") or "").strip()) if samples else None
    return NO_SAMPLE_METHODS.get(m.group(0).upper(), NO_ACCESS_METHOD) if m else NO_ACCESS_METHOD


def proposed(src: Dict[str, Optional[str]], samples: List[dict], finds: List[dict], status: str) -> Dict[str, str]:
    """The values James proposes for the Source Record fields the inspector left empty."""
    first = samples[0] if samples else {}
    keys = substance_keys(finds) or list(dict.fromkeys(f["key"] for f in finds if f.get("key")))
    application = ", ".join(x for x in (first.get("part"), first.get("material")) if x)
    pp = part_i_proposal(first.get("material") or "", first.get("part") or "", first.get("location") or "") if samples else None
    part = pp["part"] if pp else ""
    refs = [FIELDS["ihm_references"][k] for k in keys if k in FIELDS["ihm_references"]]
    materials = [FIELDS["hazardous_materials"][k] for k in keys if k in FIELDS["hazardous_materials"]]
    method = LAB_METHOD if finds else no_sample_method(samples) if status in ("pchm", "confirmed") and samples else (
        NO_ACCESS_METHOD if status == "pchm" else "")
    ident = {"confirmed": "Confirmed by laboratory analysis" if finds else "", "pchm": "PCHM",
             "negative": NEGATIVE_STATUS, "open": ""}[status]
    return {"application": application, "ihm_part": part, "ihm_reference": "; ".join(refs),
            "hazardous_material": "; ".join(materials), "identification_method": method,
            "identification_status": ident,
            # chunk C: "to confirm: I-2 or I-3?" when James is not sure; empty when it is (or the inspector chose)
            "ihm_part_to_confirm": "" if not pp or pp["sure"] or (src.get("ihm_part") or "").strip() else pp["why"]}


def value(src: Dict[str, Optional[str]], auto: Dict[str, str], field: str) -> str:
    """What the record shows for a field: the inspector's own text, else James's proposal."""
    own = (src.get(field) or "").strip()
    return own or auto.get(field, "")
