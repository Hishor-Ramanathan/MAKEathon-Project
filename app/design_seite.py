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
from design.graph import dot  # noqa: E402
from design.llm import LiteLLM  # noqa: E402
from design.website import Firmenwebsite, UnsichereAdresse  # noqa: E402

LAEUFE = ROOT / "eval" / "laeufe"
BEWERTUNGEN = ROOT / "eval" / "bewertungen.csv"
NEU = "Neuer Lauf"
URTEILE = ("passt", "teilweise", "falsch")
URTEIL_HILFE = """
**Worauf sich ein Urteil bezieht:** auf den einen Schritt darüber, gemessen an den Fragen unter «Prüft beim Lesen».
Ihr vergleicht mit dem Steckbrief und dem gesunden Menschenverstand, nicht mit Fachwissen.

| Urteil | Heisst | Beispiel Bäckerei, Schritt 3 |
|---|---|---|
| **passt** | alle Prüffragen Ja | Bestellprognose gewählt, löst «bleibt viel übrig» |
| **teilweise** | Richtung stimmt, etwas fehlt | richtige Option, aber Daten als knapp bewertet |
| **falsch** | Hauptfrage Nein oder erfunden | gewählt wird, was im Steckbrief nicht vorkommt |

Bei «teilweise» und «falsch» ins Feld «Warum?» schreiben, was ihr erwartet hättet. Das ist der wertvollste Teil.
"""
SPALTEN = ["zeit", "lauf", "person", "schritt", "urteil", "kommentar"]
DEMO_LAUF, DEMO_NAME = "baeckerei_1", "Bäckerei"  # a saved eval run, committed in eval/laeufe/
# (key, title, question, example); the example is the bakery test case, split by question
FELDER = (
    ("betrieb", "Betrieb", "Wer seid ihr, was bietet ihr an, wie gross?",
     "Bäckerei-Konditorei mit 4 Filialen und 35 Mitarbeitenden."),
    ("ablauf", "Ablauf", "Welcher Arbeitsablauf braucht viel Zeit, Erfahrung oder Wissen? Wer macht was?",
     "Jeden Abend schätzt die Filialleitung aus Erfahrung, wie viel Brot für den nächsten Tag bestellt wird. "
     "Allergen- und Deklarationsregeln prüft heute die Produktionsleiterin bei jedem neuen Produkt von Hand."),
    ("problem", "Wo es hakt", "Was läuft heute schlecht, kostet Geld oder nervt?",
     "Oft bleibt viel übrig oder es ist am Nachmittag ausverkauft."),
    ("daten", "Daten und Systeme", "Welche Daten, Listen oder Programme gibt es dazu?",
     "Die Kassendaten der letzten 3 Jahre pro Artikel und Filiale liegen im Kassensystem."),
)
PFLICHT = ("betrieb", "problem")
# Per step: what the Praxisleitfaden wants from it (Teil 2) and yes/no questions a non-expert can check against the
# Steckbrief. «passt» = all yes, «teilweise» = some, «falsch» = the main question is no.
SOLL = {
    "1 Unternehmen": (
        "Das KMU verstehen, bevor man über KI redet: Was bietet es an, was soll wachsen, was kann es gut, wo fehlt es "
        "(oft an Leuten oder an Wissen, das nur eine Person hat). S. 29–31.",
        ["Stimmen Produkte und Fähigkeiten mit dem Steckbrief überein, ohne Erfundenes?",
         "Ist beim Engpass das echte Problem aus dem Steckbrief genannt?",
         "Würdet ihr die offenen Fragen dem KMU wirklich stellen?"]),
    "2 Prozess": (
        "Die Arbeitsschritte finden, bei denen Menschen viel wissen oder viele Daten verarbeiten müssen: dort kann KI "
        "helfen. WIA = braucht Erfahrung und Urteil, DIA = viele Daten sammeln und auswerten. S. 32, 39.",
        ["Steht jede Aufgabe so im Steckbrief (das Zitat in Anführungszeichen zeigt die Stelle)?",
         "Fehlt eine offensichtliche Aufgabe aus dem Steckbrief?",
         "Passt WIA/DIA: Urteil und Erfahrung → WIA, Daten sammeln/auswerten → DIA?"]),
    "3 Priorisierung": (
        "Aus den Aufgaben 3–4 mögliche KI-Anwendungen machen und nach Nutzen (Wirkung) und Umsetzbarkeit "
        "(Machbarkeit: Daten da? Leute da? Risiko?) ordnen. Quick Win = hoher Nutzen und gut machbar. S. 31–32.",
        ["Würdet ihr als KMU mit der gewählten Option anfangen?",
         "Sind die Begründungen nachvollziehbar, z. B. Machbarkeit tief, wenn Daten fehlen?",
         "Löst die gewählte Option das Problem aus «Wo es hakt»?"]),
    "4 Ziele": (
        "Messbar machen, was die KI bringen soll: jedes Ziel mit Kennzahl (KPI) und Zielwert. Marktpotenzial = Nutzen "
        "für Kundschaft, Optimierung = intern schneller/günstiger. S. 33–34.",
        ["Kann man jede Kennzahl im Betrieb wirklich messen?",
         "Ist der Zielwert realistisch und nicht aus der Luft gegriffen?",
         "Gibt es neben Kostensenkung auch einen Nutzen für Kundschaft oder Mitarbeitende?"]),
    "5 Nutzer": (
        "Die Person verstehen, die später mit der KI arbeitet: was sie nervt (Pains), was sie gern macht (Gains, die "
        "KI darf sie nicht wegnehmen). Kurze Geschichte in 3 Szenen: vorher, Problem, gelöst. S. 36–38.",
        ["Ist die Persona die Person aus dem Steckbrief, die den Ablauf macht?",
         "Klingen Pains und Gains nach echtem Arbeitsalltag?",
         "Sind die Punkte «im Workshop prüfen» echte offene Annahmen?"]),
    "6 Problemstellung": (
        "Das Problem in einem Satz auf den Punkt bringen (Point of View) und als Frage öffnen: «Wie können wir …». "
        "Das ist der Auftrag für die Lösungsideen. S. 38–40.",
        ["Versteht jemand ohne Vorwissen den Point of View?",
         "Beschreibt er das Problem, nicht schon eine Lösung oder Technik?"]),
    "7 Lösung": (
        "8 verschiedene Ideen sammeln (Crazy 8), die beste nach Machbarkeit und Wirtschaftlichkeit wählen und "
        "festlegen, "
        "wie man sie klein testet (Prototyp und Testplan). S. 40–43.",
        ["Sind die 8 Ideen wirklich verschieden, nicht 8× dasselbe?",
         "Ist der Prototyp klein genug für einen ersten Test?",
         "Könnte das KMU den Testplan so durchführen: wer testet, woran sieht man Erfolg?"]),
}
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


def beispiel_einfuegen() -> None:
    for feld, _, _, text in FELDER:
        st.session_state[feld] = text


def website_lesen(url: str) -> None:
    try:
        entwurf = Firmenwebsite(url).steckbrief(LiteLLM())
    except (UnsichereAdresse, OSError) as fehler:
        st.session_state.website_meldung = f"Website nicht lesbar: {fehler}"
        return
    st.session_state.betrieb = entwurf.hinweis or "\n".join(f"{a.feld}: {a.aussage}" for a in entwurf.angaben)
    st.session_state.website_meldung = (f"{len(entwurf.angaben)} Angaben übernommen, {len(entwurf.verworfen)} "
                                        "verworfen (Zitat nicht auf der Seite). Die anderen Felder bitte selbst "
                                        "ausfüllen: die stehen fast nie auf einer Website.")


def steckbrief_text() -> str:
    return "\n".join(f"{titel}: {st.session_state[feld].strip()}" for feld, titel, _, _ in FELDER
                     if st.session_state.get(feld, "").strip())


def eingabe() -> str | None:
    """Returns the run to show: the demo, or the new run once Pythia is done; else None."""
    demo, beispiel = st.columns(2)
    if demo.button(f"Demo ansehen ({DEMO_NAME}, sofort, ohne KI-Aufruf)", type="primary"):
        return DEMO_LAUF
    beispiel.button("Beispiel in die Felder einfügen", on_click=beispiel_einfuegen)

    st.markdown("#### Steckbrief\nVier Fragen, je 1–3 Sätze in eigenen Worten. Pflicht sind **Betrieb** und **Wo es "
                "hakt**; ohne konkretes Problem bleibt Pythia bei Schritt 1 und gibt Fragen zurück.")
    url_spalte, knopf = st.columns([3, 1])
    url = url_spalte.text_input("Website des KMU (optional, füllt «Betrieb» vor)", placeholder="www.beispiel.ch")
    knopf.button("Website lesen", disabled=not url, on_click=website_lesen, args=(url,))
    if meldung := st.session_state.pop("website_meldung", None):
        st.caption(meldung)
    for feld, titel, frage, text in FELDER:
        st.text_area(f"{titel}: {frage}", key=feld, height=90, placeholder=f"z. B. {text}")

    bereit = all(st.session_state.get(f, "").strip() for f in PFLICHT)
    if not st.button("Pythia starten (rund 1–2 Minuten)", disabled=not bereit):
        return None
    steckbrief = steckbrief_text()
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
    with st.expander("Wissensgraph: wie dieser Lauf zusammenhängt", expanded=True):
        st.caption("Von links nach rechts: Zitat aus dem Steckbrief → Wissensaufgabe → Anwendungsoptionen (gelb = "
                   "gewählt) → Ziele mit KPI → Persona → Problem → gewählte Idee. Jeder Pfeil ist eine Verknüpfung, "
                   "die im Ergebnis steht. Eine Option ohne Pfeil von links stützt sich auf keine belegte Aufgabe.")
        st.graphviz_chart(dot(e), width="stretch")
    st.markdown(URTEIL_HILFE)
    with st.form(f"bewertung_{name}"):
        urteile = {}
        for schritt, text in schritte(e):
            st.markdown(f"### {schritt}")
            zweck, fragen = SOLL[schritt]
            st.markdown(f"**Wozu dieser Schritt:** {zweck}\n\n**Prüft beim Lesen:**\n{liste(fragen)}")
            st.markdown("**Was Pythia ausgibt:**")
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
