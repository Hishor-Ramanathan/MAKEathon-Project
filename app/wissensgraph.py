"""Tab «So funktioniert Pythia»: the KI-4-KMU method as the knowledge graph behind the Pythia-Team, with every
count read from ontology/pythia.json (content after Tim's ontology overview of 25.10., without the SPARQL answers
of a single run).

The class diagram is static SVG. The step cards and the data flow are explorers: Python builds their escaped markup,
a small st.components.v2 script only toggles classes and shows the matching detail, so a click never reruns the app."""
import textwrap
from collections import Counter
from dataclasses import dataclass
from html import escape

import streamlit as st

import fahrplan
import style
from fahrplan import SIMPLIFIED, AgentTask, DataFlow, Role, Step

INTRO = ("Drei KI-Agenten bearbeiten die Unternehmensebene der Methode KI-4-KMU in vier Stufen. Was sie tun dürfen, "
         "in welcher Reihenfolge und mit welchen Eingaben, steht nicht im Gedächtnis eines Sprachmodells, sondern in "
         "einem Wissensgraphen: alle 32 Methodenschritte mit Reihenfolge, Rollen und Quelle, dazu der Datenfluss des "
         "Teams. Die Zahlen auf dieser Seite liest die App aus derselben Datei, mit der die Agenten arbeiten.")
SCHEMA_NOTE = ("Sechs Kernklassen: vier aus dem Methodenkatalog, zwei beschreiben, wie das Pythia-Team die Schritte "
               "abarbeitet. Jeder Pfeil ist eine Relation in pythia.ttl, die Zahl zählt ihre Verbindungen.")
READING_EXAMPLE_STEP = "1.1.6"
STEPS_NOTE = ("Das Piktogramm zeigt den Agenten, der den Schritt bearbeitet. Grau und gestrichelt: Schritte ohne "
              "Agent, sie brauchen Menschen aus dem KMU im Workshop. Agent wählen hebt seine Schritte hervor, Klick "
              "auf einen Schritt zeigt alle Angaben aus der Ontologie.")
FLOW_NOTE = ("Jede Aufgabe bekommt nur die Artefakte, die sie laut Ontologie braucht, und kommt in die erste Stufe, in "
             "der alle diese Artefakte vorliegen. Aufgaben derselben Stufe brauchen nichts voneinander und laufen "
             "parallel. Jede Linie führt von der Aufgabe, die ein Artefakt liefert, zu der, die es braucht. Klick auf "
             "eine Aufgabe: blau, woher ihre Eingaben kommen, orange, wer ihre Ergebnisse weiterverwendet.")
FLOW_HINT = "Aufgabe anklicken, um zu sehen, was sie bekommt und wer ihre Ergebnisse braucht."
WORKSHOP = "Workshop ohne Agent"
# Jump links at the top of the tab: (anchor id, label); the section titles stay in render_wissensgraph.
SECTIONS = (("wg-aufbau", "Aufbau"), ("wg-schritte", "32 Schritte"), ("wg-datenfluss", "Datenfluss"),
            ("wg-graph-kb", "Graph oder Knowledge Base?"), ("wg-grenzen", "Grenzen"))
GRAPH_VS_BASE = (
    ("Inhalt", "Die Methode als Struktur: Schritte, Reihenfolge, Phase, Ebene, Rollen pro Schritt, zuständiger "
               "Agent, Datenfluss",
     "Die FHNW-Dokumente (Methodenkatalog, Praxisleitfaden, Canvas, Fachartikel), zerlegt in Textstücke"),
    ("Technik", "ontology/build.py erzeugt aus methode.json und datenfluss.json zwei Dateien: pythia.ttl "
                "(OWL/RDF in Turtle, das Modell mit Klassen und Relationen; 8 SPARQL-Kompetenzfragen prüfen es bei "
                "jedem Build) und pythia.json (derselbe Inhalt als Knotenliste). Zur Laufzeit liest Pythia nur "
                "pythia.json, ohne SPARQL",
     "Amazon Bedrock Knowledge Base mit Vektorsuche"),
    ("Beantwortet", "Welcher Schritt, welche Leitfragen, was kommt danach, wer ist zuständig, wer braucht was?",
     "Wo steht das in den FHNW-Unterlagen, auf welcher Seite?"),
    ("Genutzt von", "Ablauf der Agenten, Tool kg_query, Tab «Fahrplan & Rollen», Methodenblätter",
     "Tool kb_search der KI-Expert:in"),
)
PITCH = ("Der Wissensgraph ist die Landkarte der Methode: Schritte, Reihenfolge, Rollen. Die Knowledge Base ist die "
         "Bibliothek: die FHNW-Dokumente, aus denen Pythia zitiert.")

# Mounted into the page (no shadow root), so the .fhnw-explorer rules in theme/fhnw.css apply.
EXPLORER_JS = """
export default function ({ data, parentElement }) {
    let root = parentElement.querySelector(".fhnw-explorer");
    if (!root) {
        root = document.createElement("div");
        root.className = "fhnw-explorer";
        parentElement.appendChild(root);
    }
    root.innerHTML = data;
    const all = (selector) => [...root.querySelectorAll(selector)];
    const show = (attribute, value) => all(`[${attribute}]`).forEach((panel) => {
        panel.hidden = panel.getAttribute(attribute) !== value;
    });
    const press = (selector, chosen) => all(selector).forEach((node) => {
        node.setAttribute("aria-pressed", String(node === chosen));
    });

    // Steps: hovering an agent previews its steps, a click pins them; a card opens its detail.
    let pinned = null;
    const highlight = (agent) => all("[data-agent]").forEach((card) => {
        card.classList.toggle("is-dim", agent !== null && card.dataset.agent !== agent);
    });
    all("[data-filter]").forEach((chip) => {
        chip.addEventListener("mouseenter", () => highlight(chip.dataset.filter));
        chip.addEventListener("mouseleave", () => highlight(pinned));
        chip.addEventListener("click", () => {
            pinned = pinned === chip.dataset.filter ? null : chip.dataset.filter;
            press("[data-filter]", pinned === null ? null : chip);
            highlight(pinned);
        });
    });
    all("[data-step]").forEach((card) => card.addEventListener("click", () => {
        press("[data-step]", card);
        show("data-step-detail", card.dataset.step);
    }));

    // Data flow lines: one curve from each supplier to each task that uses its results; the chosen task colours
    // its incoming lines blue and its outgoing lines orange. Redrawn on resize, since they follow the grid.
    let chosen = null;
    const flow = root.querySelector(".fhnw-explorer__flow");
    const svg = "http://www.w3.org/2000/svg";
    const lines = flow ? document.createElementNS(svg, "svg") : null;
    const mark = () => lines && lines.querySelectorAll("path").forEach((path) => {
        path.classList.toggle("is-in", path.dataset.to === chosen);
        path.classList.toggle("is-out", path.dataset.from === chosen);
        path.classList.toggle("is-dim", chosen !== null && path.dataset.to !== chosen && path.dataset.from !== chosen);
    });
    const draw = () => {
        const box = flow.getBoundingClientRect();
        lines.replaceChildren();
        lines.setAttribute("width", flow.scrollWidth);
        lines.setAttribute("height", flow.scrollHeight);
        all("[data-task]").forEach((target) => {
            const to = target.getBoundingClientRect();
            target.dataset.suppliers.split(" ").filter(Boolean).forEach((name) => {
                const from = root.querySelector(`[data-task="${name}"]`).getBoundingClientRect();
                const x1 = from.right - box.left + flow.scrollLeft, y1 = from.top + from.height / 2 - box.top;
                const x2 = to.left - box.left + flow.scrollLeft, y2 = to.top + to.height / 2 - box.top;
                const bend = Math.max(16, (x2 - x1) / 2);
                const path = document.createElementNS(svg, "path");
                path.setAttribute("d", `M${x1},${y1} C${x1 + bend},${y1} ${x2 - bend},${y2} ${x2 - 4},${y2}`);
                path.dataset.from = name;
                path.dataset.to = target.dataset.task;
                lines.appendChild(path);
            });
        });
        mark();
    };
    if (lines) {
        lines.classList.add("fhnw-explorer__lines");
        lines.setAttribute("aria-hidden", "true");
        flow.prepend(lines);
        root._lineObserver?.disconnect();
        root._lineObserver = new ResizeObserver(draw);  // also fires when the tab becomes visible
        root._lineObserver.observe(flow);
    }

    // Data flow: a task lights up the tasks it gets input from and the tasks that use its output.
    all("[data-task]").forEach((card) => card.addEventListener("click", () => {
        chosen = card.dataset.task;
        mark();
        const suppliers = card.dataset.suppliers.split(" ");
        const consumers = card.dataset.consumers.split(" ");
        all("[data-task]").forEach((other) => {
            const name = other.dataset.task;
            other.classList.toggle("is-supplier", suppliers.includes(name));
            other.classList.toggle("is-consumer", consumers.includes(name));
            other.classList.toggle("is-dim", other !== card && !suppliers.includes(name) && !consumers.includes(name));
        });
        press("[data-task]", card);
        show("data-task-detail", card.dataset.task);
    }));
}
"""
_explorer = st.components.v2.component("wissensgraph_explorer", js=EXPLORER_JS, isolate_styles=False)

SCHEMA_WIDTH, SCHEMA_HEIGHT, BOX_HEIGHT = 1000, 470, 92
SCHEMA_LEGEND = ('<p class="fhnw-schema__legend"><span><span class="fhnw-schema__swatch"></span>aus dem '
                 'Methodenkatalog</span><span><span class="fhnw-schema__swatch is-team"></span>Pythia-Team '
                 '(Datenfluss)</span><span><strong>bearbeitetVon</strong>: der eine Agent, der den Schritt im '
                 "Pythia-Team übernimmt</span></p>")


@dataclass(frozen=True)
class SchemaClass:
    """A box of the class diagram; is_team marks the classes of the data flow (yellow) against the catalogue's."""
    name: str
    count: int
    text: str
    x: int
    y: int
    width: int
    is_team: bool = False


@dataclass(frozen=True)
class SchemaRelation:
    """An arrow of the class diagram: an object property of pythia.ttl and how many links the data holds."""
    name: str
    count: int
    path: str
    label_x: int
    label_y: int
    is_team: bool = False


def render_wissensgraph() -> None:
    """Tab «So funktioniert Pythia» on the start page; one block per section, so Streamlit's gap separates them."""
    st.markdown(style.eyebrow("So funktioniert Pythia"), unsafe_allow_html=True)
    st.header("Die Methode als Wissensgraph", anchor=False)
    st.markdown(f'<p class="fhnw-lead">{escape(INTRO)}</p>', unsafe_allow_html=True)
    try:
        steps, roles, flow = fahrplan.load_steps(), fahrplan.load_roles(), fahrplan.load_data_flow()
    except (OSError, KeyError, ValueError, fahrplan.MethodDataMissing):
        st.info(fahrplan.MISSING_DATA_NOTE)
        return
    st.markdown(section_nav(), unsafe_allow_html=True)
    st.markdown(_section("wg-aufbau", "Aufbau: Klassen und Relationen")
                + f'<p class="fhnw-small">{escape(SCHEMA_NOTE)}</p>'
                + schema_svg(schema_classes(steps, roles, flow), schema_relations(steps, flow)) + SCHEMA_LEGEND
                + f'<p class="fhnw-card__text">{escape(reading_example(steps, flow))}</p>', unsafe_allow_html=True)
    st.markdown(_section("wg-schritte", f"Die {len(steps)} Schritte des Fahrplans")
                + f'<p class="fhnw-small">{escape(STEPS_NOTE)}</p>', unsafe_allow_html=True)
    _explorer(data=agent_filter(steps, roles) + step_explorer(steps, flow), key="wissensgraph_steps")
    st.markdown(_section("wg-datenfluss", f"Datenfluss: {len(flow.tasks)} Aufgaben in {flow.stufen} Stufen")
                + f'<p class="fhnw-small">{escape(FLOW_NOTE)}</p>', unsafe_allow_html=True)
    _explorer(data=data_flow_explorer(flow, steps), key="wissensgraph_flow")
    st.markdown(_section("wg-graph-kb", "Wissensgraph oder Knowledge Base?") + graph_vs_base_table()
                + f'<p class="fhnw-card__text">«{escape(PITCH)}»</p>', unsafe_allow_html=True)
    st.markdown(_section("wg-grenzen", "Grenzen") + limits_list(steps), unsafe_allow_html=True)


def section_nav() -> str:
    """Jump links to the sections of the tab, like the table of contents of the ontology overview."""
    links = "".join(f'<a href="#{anchor}">{escape(label)}</a>' for anchor, label in SECTIONS)
    return f'<nav class="fhnw-section-nav" aria-label="Abschnitte">{links}</nav>'


def _section(anchor: str, title: str) -> str:
    """Eyebrow title with the anchor the section nav jumps to."""
    return f'<span id="{anchor}" class="fhnw-section-anchor"></span>' + style.eyebrow(title)


def schema_classes(steps: list[Step], roles: dict[str, Role], flow: DataFlow) -> list[SchemaClass]:
    """The six core classes with their number of individuals and what they hold."""
    phases = list(dict.fromkeys(step.phase for step in steps if step.phase))
    levels = list(dict.fromkeys(step.ebene for step in steps if step.ebene))
    workshop = sum(1 for step in steps if not step.pythia_rolle)
    inputs = [name for name, artefact in flow.artefacts.items() if not artefact.schritt]
    return [
        SchemaClass("Phase", len(phases), ", ".join(phases), 40, 30, 200),
        SchemaClass("Ebene", len(levels), ", ".join(levels), 40, 170, 200),
        SchemaClass("Schritt", len(steps), f"Onepager {steps[0].schritt_id} bis {steps[-1].schritt_id}, "
                                           f"{len(steps) - workshop} mit Agent, {workshop} im Workshop", 380, 160, 220),
        SchemaClass("Rolle", len(roles), ", ".join(role.kuerzel for role in roles.values()), 780, 160, 180),
        SchemaClass("Artefakt", len(flow.artefacts), f"Ergebnis eines Schritts oder Eingabe ({', '.join(inputs)})",
                    380, 350, 220, is_team=True),
        SchemaClass("Aufgabe", len(flow.tasks), f"ein Agent-Aufruf einer Rolle, Stufe 1 bis {flow.stufen}",
                    780, 350, 180, is_team=True),
    ]


def schema_relations(steps: list[Step], flow: DataFlow) -> list[SchemaRelation]:
    """The object properties between the core classes, each with the number of links in the data."""
    ids = {step.schritt_id for step in steps}
    tasks = flow.tasks.values()
    return [
        SchemaRelation("inPhase", sum(1 for step in steps if step.phase),
                       "M380 180 C 310 180, 310 76, 246 76", 312, 124),
        SchemaRelation("aufEbene", sum(1 for step in steps if step.ebene), "M380 216 L 246 216", 313, 209),
        SchemaRelation("nachfolger", sum(1 for step in steps if step.nachfolger in ids),
                       "M460 160 C 460 100, 530 100, 530 156", 495, 96),
        SchemaRelation("rolleVereinfacht", sum(len(step.rollen_vereinfacht) for step in steps),
                       "M600 182 L 774 182", 687, 176),
        SchemaRelation("rolleVertieft", sum(len(step.rollen_vertieft) for step in steps),
                       "M600 206 L 774 206", 687, 200),
        SchemaRelation("bearbeitetVon", sum(1 for step in steps if step.pythia_rolle),
                       "M600 230 L 774 230", 687, 224),
        SchemaRelation("vonRolle", sum(1 for task in tasks if task.rolle),
                       "M870 350 L 870 258", 925, 308, is_team=True),
        SchemaRelation("bearbeitet", sum(1 for step in steps if step.pythia_aufgabe in flow.tasks),
                       "M780 362 C 700 362, 660 290, 604 256", 700, 312, is_team=True),
        SchemaRelation("braucht", sum(len(task.braucht) for task in tasks),
                       "M780 392 L 606 392", 693, 386, is_team=True),
        SchemaRelation("liefert", sum(len(task.liefert) for task in tasks),
                       "M780 420 L 606 420", 693, 438, is_team=True),
        SchemaRelation("ausSchritt", sum(1 for artefact in flow.artefacts.values() if artefact.schritt),
                       "M490 350 L 490 258", 545, 308, is_team=True),
    ]


def schema_svg(classes: list[SchemaClass], relations: list[SchemaRelation]) -> str:
    """Boxes and arrows in fixed positions; colours come from fhnw.css (.fhnw-schema)."""
    markers = "".join(
        f'<marker id="fhnw-schema-arrow{kind}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
        f'markerHeight="7" orient="auto"><path class="fhnw-schema__arrow{kind}" d="M0,0 L10,5 L0,10 z"/></marker>'
        for kind in ("", "--team"))
    arrows, labels = [], []
    for relation in relations:
        kind, team = ("--team", " is-team") if relation.is_team else ("", "")
        arrows.append(f'<path class="fhnw-schema__edge{kind}" d="{relation.path}" '
                      f'marker-end="url(#fhnw-schema-arrow{kind})"/>')
        labels.append(f'<text class="fhnw-schema__label{team}" x="{relation.label_x}" y="{relation.label_y}">'
                      f'{escape(relation.name)} · {relation.count}</text>')
    boxes = "".join(_schema_box(box) for box in classes)
    return (f'<div class="fhnw-schema"><svg viewBox="0 0 {SCHEMA_WIDTH} {SCHEMA_HEIGHT}" role="img" '
            'aria-label="Kernklassen der Ontologie: Schritt mit Phase, Ebene, Rolle, Aufgabe und Artefakt">'
            f'<defs>{markers}</defs>{"".join(arrows)}{boxes}{"".join(labels)}</svg></div>')


def reading_example(steps: list[Step], flow: DataFlow) -> str:
    """One step read along its relations; empty when the step or its task is missing."""
    step = next((step for step in steps if step.schritt_id == READING_EXAMPLE_STEP), None)
    task = flow.tasks.get(step.pythia_aufgabe) if step else None
    if not step or not task:
        return ""
    return (f"Lesebeispiel: Schritt {step.schritt_id} «{step.titel}» gehört zu {step.group} und verlangt laut "
            f"Katalog {', '.join(step.rollen_vereinfacht)}. Zuständig im Pythia-Team: {step.pythia_rolle}. "
            f"Die Aufgabe {task.name} bekommt {len(task.braucht)} Artefakte und liefert {', '.join(task.liefert)}.")


def agent_filter(steps: list[Step], roles: dict[str, Role]) -> str:
    """One chip per role and one for the workshop steps, each with its number of steps."""
    counts = Counter(step.pythia_rolle for step in steps)
    chips = "".join(_filter_chip(name, counts[name]) for name in [*roles, ""])
    return f'<div class="fhnw-explorer__filters" role="group" aria-label="Schritte nach Agent zeigen">{chips}</div>'


def step_explorer(steps: list[Step], flow: DataFlow) -> str:
    """Step cards grouped by phase and level, next to the detail of the chosen step (1.1.6 at first)."""
    groups: dict[str, list[str]] = {}
    for step in steps:
        groups.setdefault(step.group, []).append(_step_card(step))
    sections = "".join(
        f'<section class="fhnw-fahrplan__group"><p class="fhnw-fahrplan__group-title">{escape(name)} · '
        f'{len(cards)}</p><div class="fhnw-fahrplan__steps">{"".join(cards)}</div></section>'
        for name, cards in groups.items())
    by_id = {step.schritt_id: step for step in steps}

    def panel(step: Step) -> str:
        hidden = "" if step.schritt_id == READING_EXAMPLE_STEP else " hidden"
        return f'<div data-step-detail="{escape(step.schritt_id)}"{hidden}>{step_detail(step, by_id, flow)}</div>'

    return (f'<div class="fhnw-explorer__steps"><div>{sections}</div><aside class="fhnw-explorer__detail" '
            f'aria-live="polite">{"".join(panel(step) for step in steps)}</aside></div>')


def step_detail(step: Step, by_id: dict[str, Step], flow: DataFlow) -> str:
    """Every attribute of the step: the card of the Fahrplan tab plus condition, roles and neighbours."""
    def roles(names: tuple[str, ...]) -> str:
        return escape(", ".join(names)) if names else "gibt es in dieser Variante nicht"

    def neighbour(step_id: str) -> str:
        return f"{escape(step_id)} {escape(by_id[step_id].titel)}" if step_id in by_id else "–"

    facts = (("Vorbedingung", escape(step.vorbedingung) or "–"),
             ("Rollen vereinfacht", roles(step.rollen_vereinfacht)),
             ("Rollen vertieft", roles(step.rollen_vertieft)),
             ("Vorgänger", neighbour(step.vorgaenger)),
             ("Nachfolger", neighbour(step.nachfolger)))
    rows = "".join(f"<dt>{label}</dt><dd>{value}</dd>" for label, value in facts)
    return fahrplan.step_markup(step, set(), SIMPLIFIED, {}, flow) + f'<dl class="fhnw-explorer__facts">{rows}</dl>'


def data_flow_explorer(flow: DataFlow, steps: list[Step]) -> str:
    """One column per Stufe with its task cards, and the detail of the chosen task below."""
    titles = {step.schritt_id: step.titel for step in steps}
    columns = []
    for stufe in range(1, flow.stufen + 1):
        tasks = [task for task in flow.tasks.values() if task.stufe == stufe]
        title = f"Stufe {stufe}" + (" · parallel" if len(tasks) > 1 else "")
        columns.append(f'<div class="fhnw-explorer__stage"><p class="fhnw-fahrplan__group-title">{title}</p>'
                       f'{"".join(_task_card(task, flow, titles) for task in tasks)}</div>')
    details = "".join(f'<div data-task-detail="{escape(task.name)}" hidden>{task_detail(task, flow, titles)}</div>'
                      for task in flow.tasks.values())
    return (f'<div class="fhnw-explorer__flow">{"".join(columns)}</div><div class="fhnw-explorer__task-detail" '
            f'aria-live="polite"><p class="fhnw-small" data-task-detail="">{escape(FLOW_HINT)}</p>{details}</div>')


def responsibility(task: AgentTask, titles: dict[str, str]) -> str:
    """What the agent is in charge of in this call: its Methodenschritte, else the results it delivers."""
    if task.schritte:
        return ", ".join(titles.get(step_id, step_id) for step_id in task.schritte)
    return ", ".join(task.liefert)


def task_detail(task: AgentTask, flow: DataFlow, titles: dict[str, str]) -> str:
    """What the agent is in charge of, where each input comes from and who uses each result."""
    def source(artefact: str) -> str:
        supplier = flow.supplier_of(artefact)
        if supplier:
            return f"von {escape(supplier.name)}"
        known = flow.artefacts.get(artefact)
        return escape(known.beschreibung) if known else "Eingabe"

    def users(artefact: str) -> str:
        consumers = [consumer.name for consumer in flow.consumers_of(artefact)]
        return f"gebraucht von {escape(', '.join(consumers))}" if consumers else "geht ins Endergebnis"

    gets = "".join(f'<li><span class="fhnw-explorer__in">{escape(name)}</span> {source(name)}</li>'
                   for name in task.braucht)
    delivers = "".join(f'<li><span class="fhnw-explorer__out">{escape(name)}</span> {users(name)}</li>'
                       for name in task.liefert)
    steps = "".join(f"<li>{escape(step_id)} {escape(titles.get(step_id, ''))}</li>" for step_id in task.schritte)
    in_charge = (f'<p class="fhnw-fahrplan__flow-label">zuständig für</p><ul class="fhnw-list">{steps}</ul>' if steps
                 else '<p class="fhnw-small">Kein eigener Methodenschritt: liefert '
                      f"{escape(responsibility(task, titles))} für die nächsten Aufgaben.</p>")
    return (f'<div class="fhnw-fahrplan__owner">{style.role_avatar(task.rolle)}<div><p class="fhnw-card__title">'
            f'{escape(task.rolle)}</p><p class="fhnw-small"><span class="fhnw-explorer__code">{escape(task.name)}'
            f'</span> · Stufe {task.stufe} von {flow.stufen}</p></div></div>{in_charge}'
            '<div class="fhnw-explorer__io"><div><p class="fhnw-fahrplan__flow-label">'
            f'bekommt ({len(task.braucht)})</p><ul class="fhnw-list">{gets}</ul></div><div>'
            f'<p class="fhnw-fahrplan__flow-label">liefert ({len(task.liefert)})</p><ul class="fhnw-list">{delivers}'
            "</ul></div></div>")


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
        ("Nur die Unternehmensebene", "Prozess- und Aufgabenebene brauchen die Menschen aus dem Prozess; Pythia "
                                      "gibt dafür Fragen mit, rechnet aber keinen Business Case."),
        ("Kein SPARQL zur Laufzeit", "Die Agenten fragen den Graphen über das Tool kg_query ab, das pythia.json "
                                     "liest. SPARQL prüft nur beim Build, dass die Ontologie ihre Kompetenzfragen "
                                     "beantwortet."),
        (f"{workshop} Schritte ohne Agent", "Sie brauchen Menschen aus dem KMU im Workshop, zum Beispiel "
                                            "Storyboarding oder Crazy 8."),
        ("Widersprüche im Katalog-Entwurf", "Die Titel von 1.1.5 und 1.1.6 weichen zwischen Onepager und Fahrplan "
                                            "ab; beide sind erfasst."),
    )
    items = "".join(f"<li><strong>{escape(title)}.</strong> {escape(text)}</li>" for title, text in limits)
    return f'<ul class="fhnw-list">{items}</ul>'


def _schema_box(box: SchemaClass) -> str:
    """Title «Name · count» and up to three wrapped lines; about 6.8 px per character of the 12.5 px text."""
    lines = textwrap.wrap(box.text, int((box.width - 28) / 6.8))[:3]
    text = "".join(f'<text class="fhnw-schema__text" x="{box.x + 14}" y="{box.y + 48 + i * 16}">{escape(line)}</text>'
                   for i, line in enumerate(lines))
    return (f'<rect class="fhnw-schema__box{" is-team" if box.is_team else ""}" x="{box.x}" y="{box.y}" '
            f'width="{box.width}" height="{BOX_HEIGHT}"/><text class="fhnw-schema__title" x="{box.x + 14}" '
            f'y="{box.y + 26}">{escape(box.name)} · {box.count}</text>{text}')


def _filter_chip(agent: str, count: int) -> str:
    """agent "" stands for the steps without agent."""
    return (f'<button type="button" class="fhnw-explorer__chip" data-filter="{escape(agent)}" aria-pressed="false">'
            f'{_agent_badge(agent)}{escape(agent or WORKSHOP)}<span class="fhnw-explorer__count">{count}</span>'
            "</button>")


def _agent_badge(role: str) -> str:
    """The agent's pictogram, the same as in «Das Pythia-Team»; a dash in a dashed box for a workshop step."""
    if not role:
        return f'<span class="fhnw-explorer__agent is-workshop" title="{WORKSHOP}">–</span>'
    return f'<span class="fhnw-explorer__agent is-icon" title="{escape(role)}">{style.role_avatar(role, 28)}</span>'


def _step_card(step: Step) -> str:
    muted = "" if step.pythia_rolle else " is-muted"
    pressed = "true" if step.schritt_id == READING_EXAMPLE_STEP else "false"
    return (f'<button type="button" class="fhnw-fahrplan__step fhnw-explorer__card{muted}" '
            f'data-step="{escape(step.schritt_id)}" data-agent="{escape(step.pythia_rolle)}" aria-pressed="{pressed}">'
            f'<span class="fhnw-explorer__card-head">{_agent_badge(step.pythia_rolle)}'
            f'<span class="fhnw-fahrplan__id">{escape(step.schritt_id)}</span></span>'
            f'<span class="fhnw-fahrplan__title">{escape(step.titel)}</span></button>')


def _task_card(task: AgentTask, flow: DataFlow, titles: dict[str, str]) -> str:
    suppliers = " ".join(sorted({supplier.name for name in task.braucht if (supplier := flow.supplier_of(name))}))
    consumers = " ".join(sorted({consumer.name for name in task.liefert for consumer in flow.consumers_of(name)}))
    return (f'<button type="button" class="fhnw-explorer__card fhnw-explorer__task" data-task="{escape(task.name)}" '
            f'data-suppliers="{escape(suppliers)}" data-consumers="{escape(consumers)}" '
            f'aria-pressed="false"><span class="fhnw-explorer__card-head">{_agent_badge(task.rolle)}'
            f'<span class="fhnw-explorer__task-role">{escape(task.rolle)}</span></span>'
            f'<span class="fhnw-explorer__duty">{escape(responsibility(task, titles))}</span>'
            f'<span class="fhnw-small">bekommt {len(task.braucht)} · liefert {len(task.liefert)}</span></button>')
