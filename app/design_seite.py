"""Design-Phase prüfen: Steckbrief (Text oder Website) → Pythia-Entwurf → Team bewertet jeden Schritt.

Start: cd app && streamlit run design_seite.py
Bewertungen landen in eval/bewertungen.csv (eine Zeile pro Schritt und Person), verknüpft mit dem Lauf in eval/laeufe/.
Ohne LLM-Aufruf bewerten: oben einen gespeicherten Lauf wählen (z. B. aus eval/design_eval.py).
"""
import csv
import sys
from datetime import datetime
from pathlib import Path

import streamlit as st

import style

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agents"))

from design.__main__ import ENV, lade_env  # noqa: E402
from design.adviser import DesignAdviser, DesignErgebnis  # noqa: E402
from design.llm import LiteLLM  # noqa: E402
from design.website import Firmenwebsite, UnsichereAdresse  # noqa: E402

LAEUFE = ROOT / "eval" / "laeufe"
BEWERTUNGEN = ROOT / "eval" / "bewertungen.csv"
NEU = "Neuer Lauf"
URTEILE = ("passt", "teilweise", "falsch")
SPALTEN = ["zeit", "lauf", "person", "schritt", "urteil", "kommentar"]
ERKLAERUNG = """
**Was Pythia hier macht:** Es bereitet die *Design-Phase* der FHNW-Methode KI-4-KMU vor (Praxisleitfaden Teil 2,
S. 24–44): Wo nützt KI diesem KMU, und welche Lösung testen wir als Prototyp? Das Ergebnis ist ein **Entwurf für den
Workshop** mit dem KMU, kein Urteil.

**Ablauf:** 1 Unternehmen (Lage, Produkte, Fähigkeiten) → 2 Prozess (Wissensaufgaben, nur mit wörtlichem Zitat aus dem
Steckbrief) → 3 Priorisierung (Wirkung × Machbarkeit, Rang rechnet der Code) → 4 Ziele mit KPI → 5 Nutzer
(Persona, Storyboard) → 6 Problemstellung (6 W, Point of View) → 7 Lösung (Crazy 8, Prototyp, Testplan).
Ohne klares Problem stoppt Pythia nach Schritt 1 und gibt Fragen für den Einstiegs-Workshop aus.

**Eure Aufgabe:** Jeden Schritt mit *passt / teilweise / falsch* bewerten und kurz sagen warum.
Die automatischen Prüfungen (Regeln im Code) stehen unten, die ersetzen euer Urteil nicht.
"""


def laeufe() -> list[str]:
    return sorted((p.stem for p in LAEUFE.glob("*.json")), reverse=True)


def liste(punkte) -> str:
    return "\n".join(f"- {p}" for p in punkte) or "- –"


def schritte(e: DesignErgebnis) -> list[tuple[str, str]]:
    """(Schrittname, Markdown) for every step the run reached."""
    u = e.unternehmen
    aus = [("1 Unternehmen", f"**Situation:** {u.situation}\n\n**KI-Verständnis:** {u.ki_verstaendnis}\n\n"
                             "**Produkte (BCG Ist → Soll):**\n"
                             + liste(f"{p.name}: {p.ist} → {p.soll}. {p.ki_frage}" for p in u.produkte)
                             + "\n\n**Fähigkeiten:**\n"
                             + liste(f"{f.name} ({f.bewertung}){': ' + f.engpass if f.engpass else ''}"
                                     for f in u.faehigkeiten)
                             + "\n\n**Offene Fragen ans KMU:**\n" + liste(u.fehlende_infos))]
    if e.prozess:
        aufgaben = (f"**{w.aufgabe}** · {w.typ} · {w.ki_art}: {w.begruendung} *«{w.zitat}»*"
                    for w in e.prozess.wissensaufgaben)
        aus.append(("2 Prozess", f"**Prozess:** {e.prozess.prozess}\n\n" + liste(aufgaben)))
    if e.rangliste:
        aus.append(("3 Priorisierung", liste(f"{i}. **{r.name}** · {r.quadrant} (Wirkung {r.wirkung}, "
                                             f"Machbarkeit {r.machbarkeit:.1f})" for i, r in enumerate(e.rangliste, 1))
                    + f"\n\n**Gewählt:** {e.gewaehlte_option.name}: {e.gewaehlte_option.wirkung_begruendung} "
                      f"{e.gewaehlte_option.machbarkeit_begruendung}"))
    if e.ziele:
        aus.append(("4 Ziele", f"**Marktpotenzial:** {e.ziele.marktpotenzial}\n\n**Optimierung:** "
                               f"{e.ziele.optimierungspotenzial}\n\n" + liste(
                                   f"{z.id} ({z.perspektive}): {z.ziel} · KPI {z.kpi} → {z.zielwert}"
                                   for z in e.ziele.ziele)))
    if e.nutzer:
        n, p = e.nutzer, e.nutzer.persona
        aus.append(("5 Nutzer", f"**Persona:** {p.rolle}\n\n**Pains:**\n{liste(p.pains)}\n\n**Gains:**\n"
                                f"{liste(p.gains)}\n\n**Storyboard:** {n.szene_vorher} → {n.szene_problem} → "
                                f"{n.szene_geloest}\n\n**Im Workshop prüfen:**\n{liste(n.im_workshop_pruefen)}"))
    if e.problem:
        aus.append(("6 Problemstellung", f"**Point of View:** {e.problem.point_of_view}\n\n"
                                         f"**Wie können wir …** {e.problem.wie_koennen_wir}"))
    if e.loesung:
        lo = e.loesung
        aus.append(("7 Lösung", "**Crazy 8 (technisch / wirtschaftlich):**\n" + liste(
            f"{i.titel} ({i.technische_machbarkeit}/{i.wirtschaftliche_tragfaehigkeit})" for i in lo.ideen)
                    + f"\n\n**Gewählt:** {lo.gewaehlte_idee}: {lo.auswahl_begruendung}\n\n"
                      f"**Prototyp:** {lo.prototyp_typ}, {lo.fidelity}. {lo.soll_szenario}\n\n"
                      f"**Testplan:** {lo.testplan.szenario}\n" + liste(lo.testplan.kriterien)))
    return aus


def speichern(lauf: str, person: str, urteile: dict[str, tuple[str, str]]) -> None:
    neu = not BEWERTUNGEN.exists()
    with BEWERTUNGEN.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=SPALTEN)
        if neu:
            w.writeheader()
        zeit = datetime.now().isoformat(timespec="seconds")
        w.writerows({"zeit": zeit, "lauf": lauf, "person": person, "schritt": s, "urteil": u, "kommentar": k}
                    for s, (u, k) in urteile.items())


def eingabe() -> str | None:
    """Returns the name of the new run once Pythia is done, else None."""
    url = st.text_input("Website des KMU (optional)", placeholder="www.beispiel.ch")
    if st.button("Steckbrief aus Website vorschlagen", disabled=not url):
        try:
            with st.spinner("Website wird gelesen …"):
                entwurf = Firmenwebsite(url).steckbrief(LiteLLM())
        except (UnsichereAdresse, OSError) as fehler:
            st.error(f"Website nicht lesbar: {fehler}")
        else:
            st.session_state.steckbrief = entwurf.hinweis or entwurf.text
            if entwurf.verworfen:
                st.caption(f"{len(entwurf.verworfen)} Angaben verworfen (Zitat nicht auf der Seite gefunden).")
    steckbrief = st.text_area("Steckbrief", key="steckbrief", height=220, help=(
        "Wer ist das KMU, was bietet es an, wo hakt es heute? Pain Points zählen am meisten."))
    if not st.button("Pythia starten (rund 1–2 Minuten)", type="primary", disabled=len(steckbrief.strip()) < 40):
        return None
    with st.spinner("Pythia arbeitet die Design-Phase durch …"):
        ergebnis = DesignAdviser(LiteLLM()).beraten(steckbrief)
    name = "app_" + datetime.now().strftime("%Y%m%d-%H%M%S")
    LAEUFE.mkdir(exist_ok=True)
    (LAEUFE / f"{name}.json").write_text(ergebnis.model_dump_json(indent=1), encoding="utf-8")
    return name


def bewerten(name: str) -> None:
    e = DesignErgebnis.model_validate_json((LAEUFE / f"{name}.json").read_text(encoding="utf-8"))
    st.subheader(f"Lauf {name}")
    st.info(e.fazit)
    st.caption(f"Status: {e.status} · {e.tokens} Tokens · {e.dauer_s:.0f} s")
    with st.expander("Steckbrief"):
        st.write(e.steckbrief)
    with st.form(f"bewertung_{name}"):
        urteile = {}
        for schritt, text in schritte(e):
            st.markdown(f"### {schritt}")
            st.markdown(text)
            links, rechts = st.columns([1, 2])
            urteil = links.radio("Urteil", URTEILE, index=None, horizontal=True, key=f"{name}_{schritt}_u")
            kommentar = rechts.text_input("Warum?", key=f"{name}_{schritt}_k")
            if urteil:
                urteile[schritt] = (urteil, kommentar)
        person = st.text_input("Euer Kürzel", max_chars=12)
        if st.form_submit_button("Bewertung speichern", type="primary"):
            if not person or not urteile:
                st.warning("Kürzel und mindestens ein Urteil angeben.")
            else:
                speichern(name, person, urteile)
                st.success(f"{len(urteile)} Urteile gespeichert in {BEWERTUNGEN.relative_to(ROOT)}.")
    fehler = [b for b in e.befunde if not b.ok]
    with st.expander(f"Automatische Prüfungen: {len(fehler)} von {len(e.befunde)} nicht erfüllt"):
        for b in e.befunde:
            st.markdown(f"{'✓' if b.ok else '✗'} **{b.regel}** ({b.stufe}) {b.detail}")
    with st.expander("Rohdaten (JSON)"):
        st.json(e.model_dump(exclude={"steckbrief"}))


def main() -> None:
    st.set_page_config(page_title="Pythia – Design-Phase prüfen", layout="wide")
    style.inject_css()
    style.header()
    lade_env(ENV)
    st.title("Design-Phase prüfen")
    with st.expander("Was macht das hier?", expanded=True):
        st.markdown(ERKLAERUNG)
    wahl = st.selectbox("Lauf", [NEU, *laeufe()])
    if wahl == NEU:
        neu = eingabe()
        if neu:
            st.session_state.lauf = neu
    else:
        st.session_state.lauf = wahl
    if st.session_state.get("lauf"):
        bewerten(st.session_state.lauf)
    style.footer()


main()
