"""Tab «Fahrplan & Rollen»: the Fahrplan of the KI-4-KMU method, the steps Pythia covered for this case and the
roles the catalogue asks for per step (data from #42: ontology/pythia.json and ontology/rollen.json) and, per step,
the agent task of the Pythia-Team with the artefacts it gets and delivers (data flow from #57)."""
import json
import re
from collections import Counter
from dataclasses import dataclass
from html import escape
from pathlib import Path

import streamlit as st

import style
from theme import tokens

ONTOLOGY_DIR = Path(__file__).resolve().parent.parent / "ontology"
STEPS_PATH = ONTOLOGY_DIR / "pythia.json"
ROLES_PATH = ONTOLOGY_DIR / "rollen.json"
ROLE_FIELDS = {"rollen_vereinfacht", "rollen_vertieft", "pythia_rolle"}

SIMPLIFIED, IN_DEPTH = "vereinfacht", "vertieft"
VARIANT_LABELS = {SIMPLIFIED: "Vereinfachte Variante", IN_DEPTH: "Vertiefte Variante (Workshops)"}
ROLE_TITLES = {SIMPLIFIED: "Rollen in der vereinfachten Variante", IN_DEPTH: "Rollen in der vertieften Variante"}
VARIANT_SENTENCES = {
    SIMPLIFIED: ("schnell, pragmatisch und hypothesengetrieben, im kleinen Team oder als einzelne Person",
                 "Methodenkatalog S. 19–20"),
    IN_DEPTH: ("pro Phase mindestens ein Workshop mit den relevanten Rollen", "Methodenkatalog S. 20"),
}
DESIGN_THINKING_PHASES = ("Empathize", "Define", "Ideate", "Prototype", "Test")
ROLE_ORDER = tuple(tokens.ROLE_STYLES)  # catalogue order, p. 4
WORKSHOP_ONLY = "Diesen Schritt erarbeitet Ihr Team selbst in einem Workshop. Pythia liefert dafür kein Ergebnis."
ROLES_NOTE = ("Rollen laut KI-4-KMU-Methodenkatalog (Entwurf 08.05.2026). Pythia übernimmt in der vereinfachten "
              "Variante die Moderation, die Rollen zeigen, welche Perspektiven ein Schritt verlangt.")
MISSING_DATA_NOTE = ("Der Fahrplan braucht die Rollen pro Methodenschritt aus M52 (PR #43). Sie sind in diesem "
                     "Stand noch nicht enthalten.")

COVERED, RECOMMENDED, IN_DEPTH_ONLY, NOT_COVERED = (
    "von Pythia bearbeitet", "Empfehlung", "nur vertieft", "nicht bearbeitet")
STATUS_ICONS = {COVERED: "check", RECOMMENDED: "target", IN_DEPTH_ONLY: "block", NOT_COVERED: "chevron-right"}
PYTHIA_LEVEL = "Unternehmensebene"  # the only level Pythia works through before the workshop
LATER_NOTE = "Danach im Workshop mit Ihrem Team"
STEP_ID_IN_SOURCE = re.compile(r"\((\d+(?:\.\d+)+)\)")  # "12 (1.1.6)" -> 1.1.6


class MethodDataMissing(Exception):
    """ontology/pythia.json without the role fields of #42."""


@dataclass(frozen=True)
class Step:
    schritt_id: str
    titel: str
    titel_fahrplan: str
    phase: str
    ebene: str
    design_thinking: str
    kurz: str
    leitfragen: tuple[str, ...]
    quelle: str
    rollen_vereinfacht: tuple[str, ...]
    rollen_vertieft: tuple[str, ...]
    pythia_rolle: str  # role of the Pythia-Team that handles the step; empty = workshop only
    vorgaenger: str
    nachfolger: str
    pythia_aufgabe: str = ""  # agent task of the data flow (#57); empty = workshop only or older pythia.json
    liefert: tuple[str, ...] = ()
    vorbedingung: str = ""

    def roles(self, variant: str) -> tuple[str, ...]:
        return self.rollen_vereinfacht if variant == SIMPLIFIED else self.rollen_vertieft

    def in_variant(self, variant: str) -> bool:
        """The catalogue leaves a step's role list empty where the step does not exist in that variant."""
        return bool(self.roles(variant))

    @property
    def group(self) -> str:
        """"Design · Aufgabenebene · Empathize", "Build", "Run"."""
        return " · ".join(part for part in (self.phase, self.ebene, self.design_thinking) if part)


@dataclass(frozen=True)
class Role:
    name: str
    kuerzel: str
    kurz: str
    verantwortlichkeiten: tuple[str, ...]
    aufgaben: tuple[str, ...]
    quelle: str


@dataclass(frozen=True)
class Artefact:
    name: str
    schritt: str  # step that produces it; empty = input (Steckbrief, QuickCheck)
    beschreibung: str


@dataclass(frozen=True)
class AgentTask:
    """One agent call of a Pythia role: it gets only the artefacts in braucht."""
    name: str
    braucht: tuple[str, ...]
    stufe: int
    rolle: str = ""
    liefert: tuple[str, ...] = ()
    schritte: tuple[str, ...] = ()  # Methodenschritte this call works on; empty for helper calls


@dataclass(frozen=True)
class DataFlow:
    """Tasks and artefacts of ontology/pythia.json; both empty for a file older than #57."""
    tasks: dict[str, AgentTask]
    artefacts: dict[str, Artefact]

    @property
    def stufen(self) -> int:
        return max((task.stufe for task in self.tasks.values()), default=0)

    def supplier_of(self, artefact: str) -> AgentTask | None:
        """The task that delivers the artefact; None for inputs such as the Steckbrief."""
        return next((task for task in self.tasks.values() if artefact in task.liefert), None)

    def consumers_of(self, artefact: str) -> list[AgentTask]:
        return [task for task in self.tasks.values() if artefact in task.braucht]


def load_steps(path: Path | None = None) -> list[Step]:
    """Steps in Fahrplan order; MethodDataMissing while the file lacks the role fields."""
    raw = json.loads((path or STEPS_PATH).read_text(encoding="utf-8"))["knoten"]
    missing = ROLE_FIELDS - set(raw[0]) if raw else ROLE_FIELDS
    if missing:
        raise MethodDataMissing(f"missing {', '.join(sorted(missing))}")
    return in_fahrplan_order([_step(item) for item in raw])


def load_roles(path: Path | None = None) -> dict[str, Role]:
    raw = json.loads((path or ROLES_PATH).read_text(encoding="utf-8"))
    return {item["name"]: Role(item["name"], item["kuerzel"], item["kurz"], tuple(item["verantwortlichkeiten"]),
                               tuple(item["aufgaben"]), item.get("quelle", "")) for item in raw}


def load_data_flow(path: Path | None = None) -> DataFlow:
    raw = json.loads((path or STEPS_PATH).read_text(encoding="utf-8"))
    tasks = {item["name"]: AgentTask(item["name"], tuple(item.get("braucht") or ()), int(item.get("stufe") or 0),
                                     item.get("rolle", ""), tuple(item.get("liefert") or ()),
                                     tuple(item.get("schritte") or ()))
             for item in raw.get("aufgaben") or [] if item.get("name")}
    artefacts = {item["name"]: Artefact(item["name"], item.get("schritt", ""), item.get("beschreibung", ""))
                 for item in raw.get("artefakte") or [] if item.get("name")}
    return DataFlow(tasks, artefacts)


def in_fahrplan_order(steps: list[Step]) -> list[Step]:
    """Follows vorgaenger -> nachfolger from the first step without a known predecessor; the rest keeps file order."""
    by_id = {step.schritt_id: step for step in steps}
    current = next((step for step in steps if step.vorgaenger not in by_id), steps[0] if steps else None)
    ordered, seen = [], set()
    while current and current.schritt_id not in seen:
        ordered.append(current)
        seen.add(current.schritt_id)
        current = by_id.get(current.nachfolger)
    return ordered + [step for step in steps if step.schritt_id not in seen]


def recommended_ids(antwort: dict) -> set[str]:
    """Step IDs the result names: roadmap entries and sources such as "Methodenkatalog, S. 12 (1.1.6)"."""
    ids = {str(entry.get("schritt_id", "")) for entry in antwort.get("roadmap", [])}
    for quelle in antwort.get("quellen", []):
        ids.update(STEP_ID_IN_SOURCE.findall(str(quelle.get("seite", ""))))
    return ids - {""}


def step_status(step: Step, recommended: set[str], variant: str) -> list[str]:
    status = [COVERED] if step.pythia_rolle else []
    if step.schritt_id in recommended:
        status.append(RECOMMENDED)
    if variant == SIMPLIFIED and not step.in_variant(SIMPLIFIED):
        status.append(IN_DEPTH_ONLY)
    return status or [NOT_COVERED]


def workshop_roles(steps: list[Step]) -> dict[str, list[str]]:
    """In-depth variant: per design-thinking phase every role that at least one step asks for, in catalogue order."""
    needed = {}
    for phase in DESIGN_THINKING_PHASES:
        roles = {role for step in steps if step.design_thinking == phase for role in step.rollen_vertieft}
        if roles:
            needed[phase] = [role for role in ROLE_ORDER if role in roles] + sorted(roles - set(ROLE_ORDER))
    return needed


def team_contribution(antwort: dict, role: str) -> str:
    """The role agent's own result once the runtime returns the output field team (M56, #44); empty before.

    The keys rolle and ergebnis follow the German field names of the output; the contract comes with M56."""
    for entry in antwort.get("team") or []:
        if isinstance(entry, dict) and entry.get("rolle") == role:
            return str(entry.get("ergebnis") or "")
    return ""


def render_fahrplan(antwort: dict) -> None:
    try:
        steps, roles, flow = load_steps(), load_roles(), load_data_flow()
    except (OSError, KeyError, ValueError, MethodDataMissing):
        st.info(MISSING_DATA_NOTE)
        return
    variant = st.radio("Variante der Methode", list(VARIANT_LABELS), format_func=VARIANT_LABELS.get, horizontal=True,
                       key="fahrplan_variant", label_visibility="collapsed")
    sentence, source = VARIANT_SENTENCES[variant]
    st.markdown(f'<p class="fhnw-fahrplan__variant">«{escape(sentence)}» ({escape(source)})</p>'
                f'<p class="fhnw-fahrplan__note">{style.pythia_avatar()}<span>{escape(ROLES_NOTE)}</span></p>',
                unsafe_allow_html=True)
    recommended = recommended_ids(antwort)
    own = [step for step in steps if step.ebene == PYTHIA_LEVEL]
    st.markdown(fahrplan_markup(own, recommended, variant) + later_markup(steps), unsafe_allow_html=True)

    by_id = {step.schritt_id: step for step in own}
    default = next((i for i, step in enumerate(own) if step.schritt_id in recommended), 0)
    chosen = st.selectbox("Schritt auswählen", list(by_id), index=default, key="fahrplan_step",
                          format_func=lambda step_id: f"{step_id} · {by_id[step_id].titel}")
    step = by_id[chosen]
    st.markdown(step_markup(step, recommended, variant, antwort, flow), unsafe_allow_html=True)
    st.markdown(roles_markup(step, roles, variant), unsafe_allow_html=True)
    if variant == IN_DEPTH:
        st.markdown(style.eyebrow("Wen braucht Ihr KMU in den Workshops?")
                    + workshop_markup(workshop_roles(steps)), unsafe_allow_html=True)


def fahrplan_markup(steps: list[Step], recommended: set[str], variant: str) -> str:
    groups: dict[str, list[str]] = {}
    for step in steps:
        status = step_status(step, recommended, variant)
        muted = " is-muted" if not {COVERED, RECOMMENDED} & set(status) else ""
        groups.setdefault(step.group, []).append(
            f'<li class="fhnw-fahrplan__step{muted}"><span class="fhnw-fahrplan__id">{escape(step.schritt_id)}</span>'
            f'<span class="fhnw-fahrplan__title">{escape(step.titel)}</span>{_status_markup(status)}</li>')
    sections = "".join(f'<section class="fhnw-fahrplan__group"><p class="fhnw-fahrplan__group-title">{escape(name)}'
                       f'</p><ol class="fhnw-fahrplan__steps">{"".join(cards)}</ol></section>'
                       for name, cards in groups.items())
    return f'<div class="fhnw-fahrplan">{sections}</div>'


def later_markup(steps: list[Step]) -> str:
    """The levels after the Unternehmensebene, one line per group instead of every step."""
    counts = Counter(" · ".join(part for part in (step.phase, step.ebene) if part)
                     for step in steps if step.ebene != PYTHIA_LEVEL)
    rows = "".join(f'<li class="fhnw-fahrplan__step is-muted"><span class="fhnw-fahrplan__title">{escape(name)}</span>'
                   f'<span class="fhnw-fahrplan__id">{n} Schritte</span></li>' for name, n in counts.items())
    return (f'<div class="fhnw-fahrplan"><section class="fhnw-fahrplan__group"><p class="fhnw-fahrplan__group-title">'
            f'{LATER_NOTE}</p><ol class="fhnw-fahrplan__steps">{rows}</ol></section></div>')


def step_markup(step: Step, recommended: set[str], variant: str, antwort: dict, flow: DataFlow) -> str:
    fahrplan_title = (f'<p class="fhnw-small">Im Fahrplan: «{escape(step.titel_fahrplan)}»</p>'
                      if step.titel_fahrplan and step.titel_fahrplan != step.titel else "")
    questions = "".join(f"<li>{escape(question)}</li>" for question in step.leitfragen)
    questions_html = (f'<p class="fhnw-list-title">{style.icon("question-mark")}Leitfragen</p>'
                      f'<ul class="fhnw-list">{questions}</ul>' if questions else "")
    if step.pythia_rolle:
        owner = (f'{style.role_avatar(step.pythia_rolle)}<span>zuständig im Pythia-Team: '
                 f'<strong>{escape(step.pythia_rolle)}</strong></span>')
    else:
        owner = f"<span>{escape(WORKSHOP_ONLY)}</span>"
    contribution = team_contribution(antwort, step.pythia_rolle) if step.pythia_rolle else ""
    contribution_html = (f'<p class="fhnw-fahrplan__contribution"><strong>Beitrag im Pythia-Team:</strong> '
                         f'{escape(contribution)}</p>' if contribution else "")
    return (f'<article class="fhnw-card fhnw-fahrplan__detail"><p class="fhnw-card__meta">Schritt '
            f'{escape(step.schritt_id)} · {escape(step.group)}</p><p class="fhnw-card__title">{escape(step.titel)}</p>'
            f'{fahrplan_title}<p class="fhnw-card__text">{escape(step.kurz)}</p>'
            f'{_status_markup(step_status(step, recommended, variant))}{questions_html}'
            f'<p class="fhnw-small">{style.icon("textbook")}Quelle: {escape(step.quelle)}</p>'
            f'<div class="fhnw-fahrplan__owner">{owner}</div>{data_flow_markup(step, flow)}{contribution_html}'
            '</article>')


def data_flow_markup(step: Step, flow: DataFlow) -> str:
    """Agent task, Stufe, «bekommt» and «liefert» of the step, folded away as technical background (it shows how
    the pipeline works, not what the KMU has to do); empty for workshop steps and older data."""
    task = flow.tasks.get(step.pythia_aufgabe)
    if not task:
        return ""

    def artefact_list(names: tuple[str, ...]) -> str:
        items = "".join(_artefact_item(name, flow.artefacts.get(name), step.schritt_id) for name in names)
        return f'<ul class="fhnw-list fhnw-fahrplan__artefacts">{items}</ul>'

    return (f'<details class="fhnw-fahrplan__flow fhnw-role__details"><summary>Technischer Hintergrund: so '
            f'bearbeitet Pythia diesen Schritt</summary><p class="fhnw-list-title">{style.icon("route")}Agent-Aufgabe'
            f'</p><p class="fhnw-card__text"><strong>{escape(task.name)}</strong> · Stufe {task.stufe} von '
            f'{flow.stufen}</p><p class="fhnw-fahrplan__flow-label">bekommt</p>{artefact_list(task.braucht)}'
            f'<p class="fhnw-fahrplan__flow-label">liefert</p>{artefact_list(step.liefert)}</details>')


def roles_markup(step: Step, roles: dict[str, Role], variant: str) -> str:
    names = step.roles(variant)
    title = f"{ROLE_TITLES[variant]} ({len(names)})"
    if not names:
        return (f'{style.eyebrow(title)}<p class="fhnw-small">Diesen Schritt gibt es nur in der vertieften Variante, '
                "mit einem Workshop.</p>")
    figures = "".join(_role_figure(name, roles.get(name)) for name in names)
    return f'{style.eyebrow(title)}<div class="fhnw-roles">{figures}</div>'


def workshop_markup(needed: dict[str, list[str]]) -> str:
    def row(phase: str, names: list[str]) -> str:
        figures = "".join(f'<span class="fhnw-workshop__role">{style.role_avatar(name)}{escape(name)}</span>'
                          for name in names)
        return (f'<div class="fhnw-workshop"><p class="fhnw-workshop__phase">{escape(phase)}</p>'
                f'<div class="fhnw-workshop__roles">{figures}</div></div>')

    return f'<div class="fhnw-workshops">{"".join(row(phase, names) for phase, names in needed.items())}</div>'


def _status_markup(status: list[str]) -> str:
    return "".join(f'<span class="fhnw-fahrplan__status">{style.icon(STATUS_ICONS[label])}{escape(label)}</span>'
                   for label in status)


def _artefact_item(name: str, artefact: Artefact | None, current_step: str) -> str:
    source = artefact.schritt if artefact else ""
    source_html = f" aus Schritt {escape(source)}" if source and source != current_step else ""
    description = f": {escape(artefact.beschreibung)}" if artefact and artefact.beschreibung else ""
    return f"<li><strong>{escape(name)}</strong>{source_html}{description}</li>"


def _role_figure(name: str, role: Role | None) -> str:
    duties = "".join(f"<li>{escape(duty)}</li>" for duty in role.verantwortlichkeiten) if role else ""
    details = (f'<details class="fhnw-role__details"><summary>Verantwortlichkeiten</summary><ul class="fhnw-list">'
               f"{duties}</ul></details>" if duties else "")
    return (f'<div class="fhnw-role">{style.role_avatar(name)}<div><p class="fhnw-role__name">{escape(name)}</p>'
            f'<p class="fhnw-role__text">{escape(role.kurz if role else "")}</p>{details}</div></div>')


def _step(item: dict) -> Step:
    def single(value: object) -> str:
        """vorgaenger and nachfolger are one step ID; a list keeps its first entry."""
        if isinstance(value, list):
            return str(value[0]) if value else ""
        return str(value or "")

    return Step(
        schritt_id=item["schritt_id"], titel=item.get("titel", ""), titel_fahrplan=item.get("titel_fahrplan", ""),
        phase=item.get("phase", ""), ebene=item.get("ebene", ""), design_thinking=item.get("design_thinking", ""),
        kurz=item.get("kurz", ""), leitfragen=tuple(item.get("leitfragen") or ()), quelle=item.get("quelle", ""),
        rollen_vereinfacht=tuple(item.get("rollen_vereinfacht") or ()),
        rollen_vertieft=tuple(item.get("rollen_vertieft") or ()), pythia_rolle=item.get("pythia_rolle") or "",
        vorgaenger=single(item.get("vorgaenger")), nachfolger=single(item.get("nachfolger")),
        pythia_aufgabe=item.get("pythia_aufgabe") or "", liefert=tuple(item.get("liefert") or ()),
        vorbedingung=item.get("vorbedingung") or "")
