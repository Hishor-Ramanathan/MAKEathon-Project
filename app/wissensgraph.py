"""Tab «So funktioniert Pythia»: the KI-4-KMU method as the knowledge graph behind the Pythia-Team, with every
count read from ontology/pythia.json (content after Tim's ontology overview of 25.10., without the SPARQL answers
of a single run)."""
from html import escape

import streamlit as st

import fahrplan
import style
from fahrplan import SIMPLIFIED, AgentTask, DataFlow, Role, Step

INTRO = ("Pythia kennt die Methode KI-4-KMU der FHNW nicht aus dem Gedächtnis eines Sprachmodells, sondern aus einem "
         "Wissensgraphen: die Methodenschritte mit Reihenfolge, Rollen und Quelle, dazu der Datenfluss des "
         "Pythia-Teams. Die Zahlen auf dieser Seite liest die App aus derselben Ontologie, mit der die Agenten "
         "arbeiten.")
READING_EXAMPLE_STEP = "1.1.6"
STEPS_NOTE = ("Grau: Schritte, die Pythia nicht bearbeitet. Sie brauchen Menschen aus dem KMU im Workshop oder gibt "
              "es nur in der vertieften Variante.")
FLOW_NOTE = ("Jede Aufgabe bekommt nur die Artefakte, die sie laut Ontologie braucht. Aufgaben derselben Stufe "
             "brauchen nichts voneinander und laufen parallel.")
GRAPH_VS_BASE = (
    ("Inhalt", "Die Methode als Struktur: Schritte, Reihenfolge, Phase, Ebene, Rollen pro Schritt, zuständiger "
               "Agent, Datenfluss",
     "Die FHNW-Dokumente (Methodenkatalog, Praxisleitfaden, Canvas, Fachartikel), zerlegt in Textstücke"),
    ("Technik", "Dateien im Repo: pythia.ttl (OWL, mit SPARQL geprüft) und pythia.json (zur Laufzeit gelesen)",
     "Amazon Bedrock Knowledge Base mit Vektorsuche"),
    ("Beantwortet", "Welcher Schritt, welche Leitfragen, was kommt danach, wer ist zuständig, wer braucht was?",
     "Wo steht das in den FHNW-Unterlagen, auf welcher Seite?"),
    ("Genutzt von", "Ablauf der Agenten, Tool kg_query, Tab «Fahrplan & Rollen», Methodenblätter",
     "Tool kb_search der KI-Expert:in"),
)
PITCH = ("Der Wissensgraph ist die Landkarte der Methode: Schritte, Reihenfolge, Rollen. Die Knowledge Base ist die "
         "Bibliothek: die FHNW-Dokumente, aus denen Pythia zitiert.")


def render_wissensgraph() -> None:
    """Tab «So funktioniert Pythia» on the start page."""
    st.markdown(style.eyebrow("So funktioniert Pythia"), unsafe_allow_html=True)
    st.header("Die Methode als Wissensgraph", anchor=False)
    st.markdown(f'<p class="fhnw-lead">{escape(INTRO)}</p>', unsafe_allow_html=True)
    try:
        steps, roles, flow = fahrplan.load_steps(), fahrplan.load_roles(), fahrplan.load_data_flow()
    except (OSError, KeyError, ValueError, fahrplan.MethodDataMissing):
        st.info(fahrplan.MISSING_DATA_NOTE)
        return
    sections = (
        style.eyebrow("Aufbau") + structure_tiles(steps, roles, flow)
        + f'<p class="fhnw-card__text">{escape(reading_example(steps, flow))}</p>',
        style.eyebrow(f"Die {len(steps)} Schritte des Fahrplans")
        + f'<p class="fhnw-small">{escape(STEPS_NOTE)}</p>' + fahrplan.fahrplan_markup(steps, set(), SIMPLIFIED),
        style.eyebrow(f"Datenfluss: {len(flow.tasks)} Aufgaben in {flow.stufen} Stufen")
        + f'<p class="fhnw-small">{escape(FLOW_NOTE)}</p>' + data_flow_stages(flow),
        style.eyebrow("Wissensgraph oder Knowledge Base?") + graph_vs_base_table()
        + f'<p class="fhnw-card__text">«{escape(PITCH)}»</p>',
        style.eyebrow("Grenzen") + limits_list(steps),
    )
    for section in sections:  # one block each, so Streamlit's block gap separates them
        st.markdown(section, unsafe_allow_html=True)


def structure_tiles(steps: list[Step], roles: dict[str, Role], flow: DataFlow) -> str:
    """The core classes of the ontology as key figures."""
    workshop = sum(1 for step in steps if not step.pythia_rolle)
    return style.kpi_tiles([
        style.Tile("Methodenschritte", str(len(steps)), "route",
                   note=f"{len(steps) - workshop} mit Agent, {workshop} im Workshop"),
        style.Tile("Rollen", str(len(roles)), "building-simple", note="aus dem Methodenkatalog"),
        style.Tile("Aufgaben", str(len(flow.tasks)), "clipboard-checklist", note=f"in {flow.stufen} Stufen"),
        style.Tile("Artefakte", str(len(flow.artefacts)), "textbook", note="Ergebnisse und Eingaben"),
    ])


def reading_example(steps: list[Step], flow: DataFlow) -> str:
    """One step read along its relations; empty when the step or its task is missing."""
    step = next((step for step in steps if step.schritt_id == READING_EXAMPLE_STEP), None)
    task = flow.tasks.get(step.pythia_aufgabe) if step else None
    if not step or not task:
        return ""
    return (f"Lesebeispiel: Schritt {step.schritt_id} «{step.titel}» gehört zu {step.group} und verlangt laut "
            f"Katalog {', '.join(step.rollen_vereinfacht)}. Zuständig im Pythia-Team: {step.pythia_rolle}. "
            f"Die Aufgabe {task.name} bekommt {len(task.braucht)} Artefakte und liefert {', '.join(task.liefert)}.")


def data_flow_stages(flow: DataFlow) -> str:
    """One block per Stufe with its tasks, each under the avatar of its role."""
    sections = []
    for stufe in range(1, flow.stufen + 1):
        tasks = [task for task in flow.tasks.values() if task.stufe == stufe]
        title = f"Stufe {stufe}" + (" · parallel" if len(tasks) > 1 else "")
        sections.append(f'<section class="fhnw-fahrplan__group"><p class="fhnw-fahrplan__group-title">{title}</p>'
                        f'<div class="fhnw-roles">{"".join(_task_figure(task) for task in tasks)}</div></section>')
    return "".join(sections)


def graph_vs_base_table() -> str:
    rows = "".join(f"<tr><th>{escape(label)}</th><td>{escape(graph)}</td><td>{escape(base)}</td></tr>"
                   for label, graph, base in GRAPH_VS_BASE)
    return ('<div class="fhnw-table-wrap"><table class="fhnw-table"><thead><tr><th></th>'
            "<th>Wissensgraph (Ontologie)</th><th>Knowledge Base</th></tr></thead>"
            f"<tbody>{rows}</tbody></table></div>")


def limits_list(steps: list[Step]) -> str:
    """What the graph deliberately does not do; the counts come from the steps."""
    workshop = sum(1 for step in steps if not step.pythia_rolle)
    limits = (
        ("Kein Graph-Server", f"Die Ontologie liegt als Datei im Repo. Für {len(steps)} Schritte reicht eine Datei, "
                              "eine Graph-Datenbank lohnt sich erst für Fragen über viele Beratungen."),
        ("Keine Firmendaten im Graphen", "Begriffe wie Produkt, Anwendungsoption oder KPI sind als Schema definiert. "
                                         "Die Werte eines KMU stehen im Ergebnis der Agenten, nicht im Graphen."),
        ("Reihenfolge im Team weicht bewusst ab", "Pythia klärt das Problem (1.2.1, 1.3.2.2) vor den KI-Optionen "
                                                  "(1.1.5), weil der Katalog für 1.2.1 einen gewählten Use Case "
                                                  "voraussetzt."),
        (f"{workshop} Schritte ohne Agent", "Sie brauchen Menschen aus dem KMU im Workshop, zum Beispiel "
                                            "Storyboarding oder Crazy 8."),
        ("Widersprüche im Katalog-Entwurf", "Die Titel von 1.1.5 und 1.1.6 weichen zwischen Onepager und Fahrplan "
                                            "ab; beide sind erfasst."),
    )
    items = "".join(f"<li><strong>{escape(title)}.</strong> {escape(text)}</li>" for title, text in limits)
    return f'<ul class="fhnw-list">{items}</ul>'


def _task_figure(task: AgentTask) -> str:
    return (f'<div class="fhnw-role">{style.role_avatar(task.rolle)}<div><p class="fhnw-role__name">'
            f'{escape(task.rolle)}</p><p class="fhnw-role__text">{escape(task.name)}<br>bekommt: '
            f'{escape(", ".join(task.braucht))}<br>liefert: {escape(", ".join(task.liefert))}</p></div></div>')
