"""Knowledge graph of one design run: what the result actually links, from the quote in the Steckbrief to the idea.

Every edge is a link that exists in the result, not drawn for the picture:
  Zitat --belegt--> Wissensaufgabe --stützt--> Anwendungsoption (names match, as in pruefung.py)
  gewählte Option --Ziel--> Ziel --wirkt auf--> Ziel (wirkt_auf ids)
  gewählte Option --für--> Persona --Problem--> Point of View --Idee--> gewählte Idee
Output is Graphviz DOT; Streamlit draws it in the browser (st.graphviz_chart), no system Graphviz needed.
"""
import textwrap

from design.pruefung import _norm

FARBE = {"zitat": "#f2f2f2", "aufgabe": "#e3eefa", "option": "#ffffff", "gewaehlt": "#fde900", "ziel": "#e6f4ea",
         "mensch": "#fdecea"}


def _label(*zeilen: str) -> str:
    text = "\n".join(textwrap.fill(z, 30) for z in zeilen if z)
    return text.replace("\\", "\\\\").replace('"', "'").replace("\n", "\\n")


def kanten(e) -> list[tuple[str, str, str]]:
    """(from, to, label) for every link in the result; e: DesignErgebnis."""
    aus = []
    if not e.prozess:
        return aus
    aufgaben = {_norm(w.aufgabe): f"w{i}" for i, w in enumerate(e.prozess.wissensaufgaben)}
    aus += [(f"z{i}", f"w{i}", "belegt") for i in range(len(e.prozess.wissensaufgaben))]
    if e.priorisierung:
        for i, o in enumerate(e.priorisierung.optionen):
            aus += [(aufgaben[_norm(a)], f"o{i}", "stützt") for a in o.wissensaufgaben if _norm(a) in aufgaben]
    gewaehlt = next((f"o{i}" for i, o in enumerate(e.priorisierung.optionen)
                     if e.gewaehlte_option and o.name == e.gewaehlte_option.name), None) if e.priorisierung else None
    if gewaehlt and e.ziele:
        ids = {z.id for z in e.ziele.ziele}
        aus += [(gewaehlt, f"g{z.id}", "Ziel") for z in e.ziele.ziele]
        aus += [(f"g{z.id}", f"g{w}", "wirkt auf") for z in e.ziele.ziele for w in z.wirkt_auf if w in ids]
    if gewaehlt and e.nutzer:
        aus.append((gewaehlt, "persona", "für"))
        if e.problem:
            aus.append(("persona", "problem", "Problem"))
            if e.loesung:
                aus.append(("problem", "idee", "Idee"))
    return aus


def dot(e) -> str:
    knoten: dict[str, tuple[str, str]] = {}  # id -> (label, colour)
    if e.prozess:
        for i, w in enumerate(e.prozess.wissensaufgaben):
            knoten[f"z{i}"] = (_label(f"«{w.zitat}»"), FARBE["zitat"])
            knoten[f"w{i}"] = (_label(w.aufgabe, f"{w.typ} · {w.ki_art}"), FARBE["aufgabe"])
    rang = {r.name: r for r in e.rangliste}
    if e.priorisierung:
        for i, o in enumerate(e.priorisierung.optionen):
            r = rang.get(o.name)
            ist_gewaehlt = bool(e.gewaehlte_option) and o.name == e.gewaehlte_option.name
            knoten[f"o{i}"] = (_label(o.name, f"{r.quadrant} · W {r.wirkung} × M {r.machbarkeit:.1f}" if r else ""),
                               FARBE["gewaehlt" if ist_gewaehlt else "option"])
    if e.ziele:
        for z in e.ziele.ziele:
            knoten[f"g{z.id}"] = (_label(f"{z.id} {z.perspektive}: {z.ziel}", f"KPI {z.kpi} → {z.zielwert}"),
                                  FARBE["ziel"])
    if e.nutzer:
        knoten["persona"] = (_label("Persona: " + e.nutzer.persona.rolle), FARBE["mensch"])
    if e.problem:
        knoten["problem"] = (_label("Point of View: " + e.problem.point_of_view), FARBE["mensch"])
    if e.loesung:
        knoten["idee"] = (_label(f"Idee: {e.loesung.gewaehlte_idee}",
                                 f"{e.loesung.prototyp_typ}, {e.loesung.fidelity}"), FARBE["gewaehlt"])

    zeilen = ['digraph G {', 'rankdir=LR; nodesep=0.25; ranksep=0.6;',
              'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10];',
              'edge [fontname="Helvetica", fontsize=9, color="#666666"];']
    zeilen += [f'{k} [label="{label}", fillcolor="{farbe}"];' for k, (label, farbe) in knoten.items()]
    zeilen += [f'{a} -> {b} [label="{t}"];' for a, b, t in kanten(e) if a in knoten and b in knoten]
    return "\n".join(zeilen + ["}"])
