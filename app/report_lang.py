"""The language of the exported IHM report: English (default) or Dutch, one choice per download.

Why a word list and not a translation service: every word in the report must be predictable and checkable.
Only text James WRITES is translated (labels, fixed choices, the sentences James builds). Text the inspector
typed (a location, a description, a free conclusion) stays exactly as typed, and Rolf's template text is never
changed. Two groups, so it is clear who chose a word:
- ROLF: words taken from Rolf's own Dutch template (IHM 26-Studenten nederlands V.01, Dec 2026);
- OWN: words James chose because his template has no word for it. Listed in docs/decisions.md for Rolf to check.
"""
import re
from typing import Dict

LANGS = ("en", "nl")


def norm(lang) -> str:
    return "nl" if str(lang or "").strip().lower() in ("nl", "nederlands", "dutch") else "en"


ROLF: Dict[str, str] = {
    # Source Record (bronblad)
    "Source": "Bron",
    "Conclusions and Recommendations": "Conclusies en/of aanbevelingen",
    "This concerns": "Dit betreft:",
    "Laboratory certificate": "Laboratoriumcertificaat",
    "Laboratory certificate reference": "Laboratoriumcertificaat",
    "Hazardous material": "Gevaarlijke stof",
    "Hazardous Material / Application": "Gevaarlijk materiaal / toepassing",
    "Estimated quantity": "Geschatte hoeveelheid",
    "Material": "Materiaal",
    "Sample": "Monsternummer",
    "Quantity (*)": "Hoeveelheid (*)",
    "Unit (*)": "Eenheid (*)",
    "Document reference": "Documentreferentie",
    "Survey Findings": "Onderzoeksbevindingen",
    # sample types (Rolf's Monstercoderingen)
    "Asbestos dust sample": "Asbeststofmonster",
    "PCB surface wipe sample": "PCB-veegmonster",
    "PCB oil sample": "PCB-oliemonster",
    # substances (Rolf's section 1.2 and his code table)
    "Asbestos": "Asbest",
    "Polychlorinated biphenyls (PCB)": "Polychloorbifenylen (PCB)",
    "Ozone-depleting substances (ODS)": "Ozonlaagafbrekende stoffen (ODS)",
    "Organotin compounds (TBT)": "Organotinverbindingen (TBT)",
    "Perfluorooctane sulfonate (PFOS)": "Perfluoroctaansulfonaat (PFOS)",
    "Hexabromocyclododecane (HBCDD)": "Hexabroomcyclododecaan (HBCDD)",
    "Polycyclic aromatic hydrocarbons (PAH)": "Polycyclische aromatische koolwaterstoffen (PAK)",
    "Per- and polyfluoroalkyl substances (PFAS)": "Per- en polyfluoralkylstoffen (PFAS)",
    "Radioactive substances": "Radioactieve stoffen",
    "Hexavalent chromium (Cr VI)": "Chroom-6 (Cr VI)",
    "Total chromium (Cr)": "Totaal chroom (Cr)",
    "Hexavalent chromium (Cr(VI))": "Chroom-6 (Cr(VI))",
    "Hexavalent Chromium (Cr VI)": "Chroom-6 (Cr VI)",
    "Cadmium": "Cadmium", "Lead": "Lood", "Mercury": "Kwik",
    "Lead (Pb)": "Lood (Pb)", "Mercury (Hg)": "Kwik (Hg)", "Cadmium (Cd)": "Cadmium (Cd)",
    "Chrysotile": "Chrysotiel", "Amosite": "Amosiet", "Crocidolite": "Crocidoliet", "Tremolite": "Tremoliet",
    "Actinolite": "Actinoliet", "Anthophyllite": "Anthofylliet",
}

OWN: Dict[str, str] = {
    # Source Record rows James adds to Rolf's seven
    "IHM category / reference": "IHM-categorie / referentie",
    "Deck level / location": "Dekniveau / locatie",
    "Material / use": "Materiaal / toepassing",
    "Identification method": "Identificatiemethode",
    "Sample / visual reference": "Monsternummer / visuele referentie",
    "Analysis method / result": "Analysemethode / analyseresultaat",
    "Reporting limit": "Rapportagegrens",
    "Identification status": "Identificatiestatus",
    "Condition / accessibility": "Conditie / bereikbaarheid",
    "Drawing reference": "Tekeningreferentie",
    "Photographic Record": "Fotografische registratie",
    "Overview": "Overzicht",
    # fixed choices (app/source_fields.json, app/conditions.json, app/ihm.py SAMPLE_TYPES)
    "Material sampling and laboratory analysis": "Materiaalbemonstering en laboratoriumanalyse",
    "Visual assessment; no safe access for sampling": "Visuele beoordeling; geen veilige toegang voor bemonstering",
    "Equipment identification and review of manufacturer material information":
        "Identificatie van de installatie en beoordeling van fabrikantgegevens",
    "Equipment documentation": "Installatiedocumentatie",
    "Documentary evidence": "Documentair bewijs",
    "Confirmed by laboratory analysis": "Bevestigd door laboratoriumanalyse",
    "Confirmed": "Bevestigd",
    "Confirmed by equipment documentation": "Bevestigd door installatiedocumentatie",
    "Confirmed (documentary)": "Bevestigd (documentair)",
    "Confirmed (visual identification)": "Bevestigd (visuele identificatie)",
    "Not hazardous: below the threshold": "Niet gevaarlijk: onder de grenswaarde",
    "Accessible": "Bereikbaar", "Partially accessible": "Gedeeltelijk bereikbaar", "Inaccessible": "Niet bereikbaar",
    "Generally intact": "Overwegend intact", "Locally worn": "Plaatselijk versleten",
    "Slightly deteriorated": "Licht verouderd", "Damaged": "Beschadigd", "Good": "Goed", "Weathered": "Verweerd",
    "Unknown": "Onbekend",
    "Bulk material sample": "Materiaalmonster",
    "Visual registration": "Visuele registratie",
    "Visual inspection; no material sample taken": "Visuele inspectie; geen materiaalmonster genomen",
    "Equipment identification; no material sample taken": "Identificatie van de installatie; geen materiaalmonster genomen",
    "Document review; no material sample taken": "Documentonderzoek; geen materiaalmonster genomen",
    "Not applicable": "Niet van toepassing",
    "Not analysed — PCHM": "Niet geanalyseerd — PCHM",
    "To be determined": "Nog te bepalen",
    "To be assigned": "Nog toe te wijzen",
    "No photographs available.": "Geen foto's beschikbaar.",
    "Draft": "Concept", "Final": "Definitief",
    # substances without a Dutch name in Rolf's template
    "Cybutryne": "Cybutryne",
    "Polybrominated biphenyls (PBB)": "Polybroombifenylen (PBB)",
    "Polybrominated diphenyl ethers (PBDE)": "Polybroomdifenylethers (PBDE)",
    "Polychlorinated naphthalenes (PCN)": "Polychloornaftalenen (PCN)",
    "Short-chain chlorinated paraffins (SCCP)": "Kortketenige gechloreerde paraffines (SCCP)",
    "Refrigerants (non-ODS)": "Koudemiddelen (geen ODS)",
    "Cadmium (Cd) and cadmium compounds": "Cadmium (Cd) en cadmiumverbindingen",
    "Lead (Pb) and lead compounds": "Lood (Pb) en loodverbindingen",
    "Mercury (Hg) and mercury compounds": "Kwik (Hg) en kwikverbindingen",
    # Part I, restrictions
    "None identified in approved results": "Geen aangetroffen in de goedgekeurde resultaten",
    "No survey restrictions registered": "Geen onderzoeksbeperkingen geregistreerd",
    "PCHM, not sampled": "PCHM, niet bemonsterd",
    "identified": "geïdentificeerd",
    "Not sampled": "Niet bemonsterd",
    "Treat as potentially containing hazardous materials (PCHM) until sampled":
        "Behandelen als mogelijk gevaarlijk materiaal (PCHM) tot het is bemonsterd",
    "Verify the parts that could not be reached before dismantling":
        "De niet bereikbare delen controleren vóór demontage",
    # Table 15 and 16, appendices
    "Classification": "Classificatie", "Number of Sources": "Aantal bronnen",
    "IHM – Confirmed hazardous materials": "IHM – Bevestigde gevaarlijke materialen",
    "IHM – Potentially Containing Hazardous Materials (PCHM)": "IHM – Mogelijk gevaarlijke materialen (PCHM)",
    "Additional HazMat – Confirmed hazardous materials": "Aanvullende HazMat – Bevestigde gevaarlijke materialen",
    "Total": "Totaal",
    "IHM Reference": "IHM-referentie",
    "No Table B materials identified": "Geen materialen uit Tabel B aangetroffen",
    # chunk D (29 Dec): Rolf's terms from his NL template, 5.1 ("niet-aangetroffen, niet-onderzochte"); TO CONFIRM BY ROLF
    "not identified": "niet aangetroffen", "not investigated": "niet onderzocht",
    "Laboratory remarks": "Opmerkingen laboratorium",
    # E-fix (29 Dec): an empty Appendix E; TO CONFIRM BY ROLF
    "No sampling plan rows recorded.": "Geen regels in het bemonsteringsplan vastgelegd.",
    "Not investigated: no sample or assessment was made for this substance; it may still be present.":
        "Niet onderzocht: voor deze stof is geen monster genomen of beoordeling gedaan; de stof kan toch aanwezig zijn.",
    "Not identified: not found in the materials that were sampled or assessed; materials that were not examined may still contain it.":
        "Niet aangetroffen: niet aangetoond in de bemonsterde of beoordeelde materialen; materialen die niet zijn onderzocht kunnen de stof toch bevatten.",
    "Table B substances: not investigated.": "Stoffen uit Tabel B: niet onderzocht.",
    "No confirmed Table B materials among the substances investigated (see 2.3).":
        "Geen bevestigde materialen uit Tabel B bij de onderzochte stoffen (zie 2.3).",
    "Plan / rev.": "Tekening / rev.", "Area": "Gebied", "Source nos.": "Bronnummers",
    "Document / evidence type": "Document / soort bewijs", "Link": "Koppeling",
    "No drawing references recorded": "Geen tekeningreferenties geregistreerd",
    "No approved laboratory results": "Geen goedgekeurde laboratoriumresultaten",
    "No desk research documents recorded": "Geen documenten uit het vooronderzoek geregistreerd",
    "missing": "ontbreekt",
    "GA drawing": "GA-tekening", "Previous IHM": "Eerdere IHM", "SDS": "Veiligheidsinformatieblad (SDS)",
    "Maintenance record": "Onderhoudsrapport", "Other": "Overig",
    # 2.2 desk research table, project information rows
    "Document": "Document", "Supplier/Component": "Leverancier/onderdeel",
    "Hazardous material present": "Gevaarlijke stof aanwezig", "Remark": "Opmerking",
    "Yes": "Ja", "No": "Nee",
    "No desk research findings recorded": "Geen bevindingen uit het vooronderzoek geregistreerd",
    "IMO Number": "IMO-nummer", "Flag": "Vlag", "Year Built": "Bouwjaar",
    "Draft: not yet authorised": "Concept: nog niet geautoriseerd",
    "No sources of this group were identified during the survey.":
        "Tijdens het onderzoek zijn geen bronnen van deze groep aangetroffen.",
}

NL: Dict[str, str] = {**ROLF, **OWN}

# Section titles James adds after 2.3.7, and their opening sentence.
SECTION_TITLES_NL = {
    "2.3.8": "Antifoulingsystemen", "2.3.9": "Polybroombifenylen (PBB)", "2.3.10": "Polybroomdifenylethers (PBDE)",
    "2.3.11": "Kortketenige gechloreerde paraffines (SCCP)", "2.3.12": "Polychloornaftalenen (PCN)",
    "2.3.13": "Polycyclische aromatische koolwaterstoffen (PAK)", "2.3.14": "Per- en polyfluoralkylstoffen (PFAS)",
    "2.3.15": "Koudemiddelen (geen ODS)", "2.3.16": "Overige stoffen"}
INTRO_NL = {
    "2.3.8": "Onderstaand overzicht bevat de onderzochte antifoulingsystemen, waaronder organotinverbindingen (TBT).",
    "2.3.15": "Onderstaand overzicht bevat de aangetroffen koudemiddelen die de ozonlaag niet aantasten (bijvoorbeeld HFK's).",
    "2.3.16": "Onderstaand overzicht bevat bronnen van stoffen die in deze rapportage geen eigen hoofdstuk hebben."}

NOTE_RULES_NL = [  # the notes app/ihm.py writes after a finding ("above 0.1 %")
    (r"^above (.+)$", r"boven \1"), (r"^not detected$", "niet aangetoond"),
    (r"^below the detection limit \((.+)\)$", r"onder de detectiegrens (\1)"),
    (r"^no threshold: any detection is listed$", "geen grenswaarde: elke aantoning wordt vermeld"),
    (r"^not in IHM Table A or B: the inspector decides how it is reported$",
     "niet in IHM-tabel A of B: de inspecteur beslist hoe het wordt gerapporteerd"),
    (r"^total chromium is a screening value: the chromium-6 result of this sample decides$",
     "totaal chroom is een indicatieve waarde: het chroom-6-resultaat van dit monster beslist"),
    (r"^total chromium without a chromium-6 result for this sample: the inspector decides$",
     "totaal chroom zonder chroom-6-resultaat voor dit monster: de inspecteur beslist")]


def decimal_nl(text: str) -> str:
    """0.1 -> 0,1 in numbers James writes itself (thresholds); a lab's own value is never touched."""
    return re.sub(r"(?<![\d.,])(\d+)\.(\d+)(?![\d.,])", r"\1,\2", text)


def t(text: str, lang: str) -> str:
    """A fixed label or phrase in the report's language. Unknown text comes back unchanged."""
    if norm(lang) == "en" or text is None:
        return text
    return NL.get(text, text)


def note(text: str, lang: str) -> str:
    if norm(lang) == "en":
        return text
    for rx, repl in NOTE_RULES_NL:
        if re.match(rx, text or ""):
            return decimal_nl(re.sub(rx, repl, text))
    return text


def conclusion(text: str, lang: str) -> str:
    """'This concerns Lead: above 100 mg/kg.' (James's own proposal, one or more sentences) in the report's
    language. A conclusion the inspector wrote is not one of these sentences and stays as typed."""
    if norm(lang) == "en" or not text:
        return text
    parts = re.findall(r"This concerns (.+?): (.+?)\.(?=\s+This concerns |\s*$)", text.strip())
    rebuilt = " ".join(f"This concerns {n}: {x}." for n, x in parts)
    if not parts or rebuilt != text.strip():
        return text
    return " ".join(f"Dit betreft: {t(n, lang)}: {note(x, lang)}." for n, x in parts)


SEPARATORS = re.compile(r"(\s–\s|\s\|\s|;\s|\s/\s|\s\+\s|,\s)")


def value(text: str, lang: str) -> str:
    """A field value: the whole value from the word list, else each piece between separators (' | ', '; ',
    ' / ', ' + ', ', ') that is in the list. Free text the inspector typed matches nothing and stays."""
    if norm(lang) == "en" or not text:
        return text
    if text in NL:
        return NL[text]
    if text.startswith("This concerns "):
        return conclusion(text, lang)
    pieces = SEPARATORS.split(text)
    out = []
    for p in pieces:
        if SEPARATORS.fullmatch(p):
            out.append(p)
            continue
        q = NL.get(p, p)
        q = re.sub(r"^(.+) detected$", lambda m: t(m.group(1), lang) + " aangetoond", q) if q == p else q
        q = re.sub(r"\bAnnex\b", "Bijlage", q) if q == p else q
        q = re.sub(r"\bTable ([AB](?:-\d)?)\b", r"Tabel \1", q)
        out.append(q)
    return "".join(out)
