"""Rules the code checks on every design result (stage 1 of the validation, docs/design-phase.md).

Each rule comes from the Praxisleitfaden or from the base prompt. `fehler` = the result breaks a rule of the
guide or invents something; `hinweis` = the guide says «in der Regel», a person should look at it.
These rules check form and honesty, not whether the content is wise: that is the judge's job (eval/design_eval.py).
"""
import re
import unicodedata
from typing import Literal

from pydantic import BaseModel

# Brands the base prompt forbids; a hit means the model named a tool instead of a kind of solution.
MARKEN = ("chatgpt", "openai", "copilot", "gemini", "claude", "salesforce", "hubspot", "zendesk", "sap ",
          "microsoft", "google", "aws", "azure", "power bi", "tableau", "notion", "zapier")


class Befund(BaseModel):
    regel: str
    schritt: str
    ok: bool
    stufe: Literal["fehler", "hinweis"]
    detail: str = ""


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold().replace("ß", "ss")
    text = re.sub(r"[«»„“”\"'‚‘’]", "", text)
    return " ".join(text.split()).strip(" .,:;")


def zitat_belegt(zitat: str, steckbrief: str) -> bool:
    """A quote counts when it is non-trivial and appears verbatim (ignoring case, quotes, spacing)."""
    z = _norm(zitat)
    return len(z) >= 8 and z in _norm(steckbrief)


def _regel(befunde: list, regel: str, schritt: str, ok: bool, detail: str = "", stufe: str = "fehler") -> None:
    befunde.append(Befund(regel=regel, schritt=schritt, ok=ok, stufe=stufe, detail="" if ok else detail))


def pruefe(e) -> list[Befund]:
    """e: DesignErgebnis (duck-typed to avoid a circular import)."""
    b: list[Befund] = []
    u = e.unternehmen
    if e.status != "nur_unternehmensebene":  # without a goal, an empty map is honest, the questions count
        _regel(b, "Produkte und Fähigkeiten erfasst", "Unternehmensebene", bool(u.produkte and u.faehigkeiten),
               "BCG-Matrix oder Capability Map leer")
    else:
        _regel(b, "Unklares Ziel: Fragen für den Einstiegs-Workshop", "Unternehmensebene", bool(u.fehlende_infos),
               "kein konkretes Ziel, aber auch keine Fragen an das KMU")

    if e.prozess:
        _regel(b, "Wissensaufgaben belegt", "Prozessebene", bool(e.prozess.wissensaufgaben),
               "keine Wissensaufgabe mit wörtlichem Zitat")

    if e.priorisierung:
        optionen = e.priorisierung.optionen
        _regel(b, "3 bis 4 Anwendungsoptionen", "Priorisierung", 3 <= len(optionen) <= 4, f"{len(optionen)} Optionen")
        bekannt = {_norm(w.aufgabe) for w in e.prozess.wissensaufgaben}
        lose = [o.name for o in optionen if not any(_norm(a) in bekannt for a in o.wissensaufgaben)]
        _regel(b, "Jede Option stützt eine belegte Wissensaufgabe", "Priorisierung", not lose,
               f"ohne belegte Wissensaufgabe: {lose}", stufe="hinweis")

    if e.ziele:
        z = e.ziele.ziele
        leer = [x.id for x in z if not x.kpi.strip() or not x.zielwert.strip()]
        _regel(b, "Jedes Ziel hat KPI und Zielwert", "Ziele", bool(z) and not leer, f"ohne KPI/Zielwert: {leer}")
        ids = {x.id for x in z}
        tot = [f"{x.id}→{w}" for x in z for w in x.wirkt_auf if w not in ids]
        _regel(b, "Ursache-Wirkung zeigt auf bestehende Ziele", "Ziele", not tot, f"unbekannte Ziele: {tot}")
        abweichend = [x.id for x in z if (x.herkunft, x.perspektive) in {("extern", "Prozesse"), ("intern", "Kunden")}]
        _regel(b, "Extern meist Kunden, intern meist Prozesse (S. 33)", "Ziele", not abweichend,
               f"prüfen: {abweichend}", stufe="hinweis")

    if e.problem:
        p = e.problem
        offen = [f for f in ("was", "wer", "warum", "wann", "wo", "wie_heute")
                 if not getattr(p, f).strip() or _norm(getattr(p, f)) == "offen"]
        _regel(b, "Sechs W-Fragen beantwortet", "Problemstellung", not offen, f"offen: {offen}", stufe="hinweis")
        _regel(b, "Point of View formuliert", "Problemstellung", len(p.point_of_view.split()) >= 6,
               "Point of View fehlt oder ist zu kurz")

    if e.loesung:
        lo = e.loesung
        _regel(b, "Crazy 8: genau 8 Ideen", "Lösung", len(lo.ideen) == 8, f"{len(lo.ideen)} Ideen")
        gewaehlt = next((i for i in lo.ideen if _norm(i.titel) == _norm(lo.gewaehlte_idee)), None)
        _regel(b, "Gewählte Idee stammt aus den Ideen", "Lösung", gewaehlt is not None,
               f"«{lo.gewaehlte_idee}» ist keine der Ideen")
        if gewaehlt:
            besser = [i.titel for i in lo.ideen if i.technische_machbarkeit > gewaehlt.technische_machbarkeit
                      and i.wirtschaftliche_tragfaehigkeit > gewaehlt.wirtschaftliche_tragfaehigkeit]
            _regel(b, "Keine Idee ist in beiden Achsen besser (2×2)", "Lösung", not besser,
                   f"besser in beiden Achsen: {besser}", stufe="hinweis")
        _regel(b, "Testplan mit Szenario, Kriterien, Rollen, Ablauf", "Lösung",
               all([lo.testplan.szenario.strip(), lo.testplan.kriterien, lo.testplan.rollen, lo.testplan.ablauf]),
               "Testplan unvollständig")

    text = _norm(e.model_dump_json(exclude={"steckbrief", "befunde"}))
    marken = sorted({m.strip() for m in MARKEN if m in text and m not in _norm(e.steckbrief)})
    _regel(b, "Keine Tool- oder Anbieternamen", "alle", not marken, f"genannt: {marken}")
    return b
