"""Methoden-Fragebogen (vertiefte Variante): the Fahrplan as a metro map, a click on a station opens the inputs
of that Methodenschritt, one question per page (data in content/methodenkatalog_inputs.json, decisions in
.claude/mrs/63-methoden-fragebogen/spec.md)."""
import json
from dataclasses import dataclass
from html import escape
from pathlib import Path

import streamlit as st

import style
from answer_store import load_progress, new_fall_id, save_progress
from metro_map import map_nodes, render_metro_map
from session import CONVERSATION, FRAGEBOGEN, go_to

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content"
INPUTS_PATH = CONTENT_DIR / "methodenkatalog_inputs.json"
DEMO_PATH = CONTENT_DIR / "fragebogen_demo_gaw.json"
MAP, QUESTION, SUMMARY = "karte", "frage", "uebersicht"
DEMO_LABEL = "Demo: GA Weissenstein ausfüllen"
ANSWER_HELP = "Stichworte genügen. Wissen Sie es nicht, lassen Sie das Feld leer und klicken Sie auf «Weiter»."
FALL_PARAM = "fall"  # ?fall=<id> reopens a saved Fall
SAVED_NOTE = "Ihre Angaben werden laufend gespeichert. Mit dem Link in der Adresszeile machen Sie später weiter."
UNSAVED_NOTE = "Speichern ist gerade nicht möglich. Ihre Angaben bleiben erhalten, solange dieses Fenster offen ist."
INTRO = ("Der Fahrplan der KI-4-KMU-Methode: Jede Station ist ein Methodenschritt. Klicken Sie auf eine Station, "
         "um ihre Fragen zu beantworten. Jede Frage dürfen Sie leer lassen.")
LEGEND = "Leere Station: noch offen · gefüllte Station: beantwortet · gelbe Station: zuletzt bearbeitet"


@dataclass(frozen=True)
class MethodStep:
    """One Methodenschritt of the catalogue with the inputs its onepager lists."""
    schritt_id: str
    titel: str
    titel_fahrplan: str  # the name on the Fahrplan overview, where it differs from the onepager
    phase: str
    ebene: str
    design_thinking: str
    vorbedingung: str
    inputs: tuple[str, ...]

    @property
    def group(self) -> str:
        """Fahrplan group: the level in Design ("Unternehmensebene"), else the phase ("Build", "Run")."""
        return self.ebene or self.phase

    @property
    def context(self) -> str:
        """"Design · Aufgabenebene · Empathize", "Build"."""
        return " · ".join(part for part in (self.phase, self.ebene, self.design_thinking) if part)


@dataclass(frozen=True)
class InputQuestion:
    """One distinct input; `key` is shared by every step that lists the same input."""
    key: str
    text: str
    step: MethodStep


def load_method_steps(path: Path = INPUTS_PATH) -> list[MethodStep]:
    """Raises ValueError naming the broken step, so a slip in the content file is quick to find."""
    raw = json.loads(path.read_text(encoding="utf-8")).get("schritte")
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"{path}: expected a non-empty list «schritte»")
    return [_method_step(path, position, item) for position, item in enumerate(raw, 1)]


def questions_for(steps: list[MethodStep]) -> list[InputQuestion]:
    """One question per distinct input, at the first step that lists it."""
    questions, seen = [], set()
    for step in steps:
        for text in step.inputs:
            key = input_key(text)
            if key not in seen:
                seen.add(key)
                questions.append(InputQuestion(key, text, step))
    return questions


def input_key(text: str) -> str:
    return " ".join(text.split()).casefold()


def groups_in_order(questions: list[InputQuestion]) -> list[str]:
    return list(dict.fromkeys(question.step.group for question in questions))


def demo_answers(questions: list[InputQuestion], path: Path = DEMO_PATH) -> dict[str, str]:
    """The GA Weissenstein answers of the demo file, keyed like the questions; unknown inputs raise ValueError."""
    raw = json.loads(path.read_text(encoding="utf-8"))["antworten"]
    answers = {input_key(text): answer for text, answer in raw.items()}
    unknown = set(answers) - {question.key for question in questions}
    if unknown:
        raise ValueError(f"{path}: no question for {sorted(unknown)}")
    return answers


def steckbrief(questions: list[InputQuestion], answers: dict[str, str]) -> str:
    """Answered inputs grouped by Methodenschritt, as the first chat message to Pythia."""
    lines = ["Angaben aus dem Methoden-Fragebogen (KI-4-KMU-Methodenkatalog, vertiefte Variante). "
             "Nicht aufgeführte Inputs hat das KMU leer gelassen."]
    current_step = None
    for question in questions:
        answer = answers.get(question.key)
        if not answer:
            continue
        if question.step is not current_step:
            current_step = question.step
            lines.append(f"\n{current_step.schritt_id} {current_step.titel}")
        lines.append(f"- {question.text}: {answer}")
    return "\n".join(lines)


def answered_step_ids(questions: list[InputQuestion], answers: dict[str, str]) -> set[str]:
    return {question.step.schritt_id for question in questions if answers.get(question.key)}


def first_question_of(questions: list[InputQuestion], step: MethodStep) -> int:
    """Position of the step's first own question; for a step whose inputs were all asked earlier, the earliest."""
    own = next((position for position, question in enumerate(questions) if question.step is step), None)
    if own is not None:
        return own
    keys = {input_key(text) for text in step.inputs}
    return next(position for position, question in enumerate(questions) if question.key in keys)


def restore_fall() -> None:
    """Once per session: a ?fall= link reopens the saved progress on the Fragebogen page."""
    if st.session_state.fragebogen_fall_checked:
        return
    st.session_state.fragebogen_fall_checked = True
    fall_id = st.query_params.get(FALL_PARAM)
    progress = load_progress(fall_id) if fall_id else None
    if progress is None:
        return
    st.session_state.fragebogen_fall_id = fall_id
    st.session_state.fragebogen_answers = {str(key): str(text) for key, text in progress.get("answers", {}).items()}
    st.session_state.fragebogen_index = max(0, int(progress.get("index", 0)))
    if progress.get("view") in (MAP, QUESTION, SUMMARY):
        st.session_state.fragebogen_view = progress["view"]
    go_to(FRAGEBOGEN)


def render_fragebogen_page() -> None:
    try:
        steps = load_method_steps()
    except (OSError, ValueError) as error:
        st.error(f"Die Fragen des Methodenkatalogs konnten nicht geladen werden: {error}")
        return
    questions = questions_for(steps)
    if not st.session_state.fragebogen_fall_id:
        st.session_state.fragebogen_fall_id = new_fall_id()
    st.query_params[FALL_PARAM] = st.session_state.fragebogen_fall_id

    st.title("Vertiefte Variante", anchor=False)
    st.caption(SAVED_NOTE if st.session_state.fragebogen_saved else UNSAVED_NOTE)
    view = st.session_state.fragebogen_view
    index = min(st.session_state.fragebogen_index, len(questions) - 1)
    if view == QUESTION:
        _render_question(questions, index)
    elif view == SUMMARY:
        _render_summary(questions)
    else:
        _render_map(steps, questions, index)


def progress_label(index: int, questions: list[InputQuestion], answers: dict[str, str]) -> str:
    """"Frage 3 von 114 · 2 beantwortet"."""
    answered = sum(1 for question in questions if answers.get(question.key))
    return f"Frage {index + 1} von {len(questions)} · {answered} beantwortet"


def _render_map(steps: list[MethodStep], questions: list[InputQuestion], index: int) -> None:
    answers = st.session_state.fragebogen_answers
    st.markdown(style.eyebrow("Fahrplan") + f'<p class="fhnw-lead">{escape(INTRO)}</p>', unsafe_allow_html=True)
    demo_column, summary_column, _ = st.columns([1.3, 1.3, 1.4])
    demo_column.button(DEMO_LABEL, on_click=_fill_demo, args=(questions,), width="stretch")
    summary_column.button("Übersicht und an Pythia übergeben", type="primary", on_click=_show, args=(SUMMARY,),
                          width="stretch")
    current = questions[index].step.schritt_id if answers or index else None
    clicked = render_metro_map(map_nodes(steps, answered_step_ids(questions, answers), current), key="fahrplan_map")
    st.caption(LEGEND)
    step = next((step for step in steps if step.schritt_id == clicked), None)
    if step is not None:
        st.session_state.fragebogen_index = first_question_of(questions, step)
        _show(QUESTION)
        st.rerun()


def _render_question(questions: list[InputQuestion], index: int) -> None:
    question = questions[index]
    step = question.step
    answers = st.session_state.fragebogen_answers
    st.button("Zur Karte", on_click=_move, args=(question, index, MAP))
    st.markdown(f'<p class="fhnw-progress-text">{escape(progress_label(index, questions, answers))}</p>',
                unsafe_allow_html=True)
    st.markdown(style.eyebrow(step.context), unsafe_allow_html=True)
    st.subheader(f"{step.schritt_id} {step.titel}", anchor=False)
    if step.vorbedingung:
        st.caption(f"Vorbedingung laut Methodenkatalog: {step.vorbedingung}")
    st.text_area(question.text, value=answers.get(question.key, ""), key=_widget_key(question), help=ANSWER_HELP,
                 placeholder="Ihre Angaben (optional)")

    back_column, skip_column, next_column = st.columns(3)
    if index == 0:
        back_column.button("Zurück", on_click=_move, args=(question, index, MAP), width="stretch")
    else:
        back_column.button("Zurück", on_click=_move, args=(question, index - 1), width="stretch")
    if index == len(questions) - 1:
        skip_column.button("Überspringen", on_click=_move, args=(None, index, SUMMARY), width="stretch")
        next_column.button("Zur Übersicht", type="primary", on_click=_move, args=(question, index, SUMMARY),
                           width="stretch")
    else:
        skip_column.button("Überspringen", on_click=_move, args=(None, index + 1), width="stretch")
        next_column.button("Weiter", type="primary", on_click=_move, args=(question, index + 1), width="stretch")
    _render_step_answers(questions, question)


def _render_summary(questions: list[InputQuestion]) -> None:
    answers = st.session_state.fragebogen_answers
    answered = [question for question in questions if answers.get(question.key)]
    st.subheader("Ihre Angaben", anchor=False)
    st.markdown(f"{len(answered)} von {len(questions)} Fragen beantwortet, "
                f"{len(questions) - len(answered)} leer gelassen.")
    for group in groups_in_order(questions):
        group_questions = [question for question in questions if question.step.group == group]
        count = sum(1 for question in group_questions if answers.get(question.key))
        with st.expander(f"{group} · {count} von {len(group_questions)} beantwortet"):
            st.markdown("\n".join(f"- **{question.step.schritt_id}** {question.text}: "
                                  f"{answers.get(question.key) or '_leer gelassen_'}" for question in group_questions))

    back_column, send_column = st.columns(2)
    back_column.button("Zur Karte", on_click=_show, args=(MAP,), width="stretch")
    send_column.button("An Pythia übergeben", type="primary", disabled=not answered, on_click=_hand_over,
                       args=(questions,), width="stretch")


def _render_step_answers(questions: list[InputQuestion], shown: InputQuestion) -> None:
    """Every question of the shown step with its answer, so a jump back shows at a glance what was entered."""
    answers = st.session_state.fragebogen_answers
    step_questions = [question for question in questions if question.step is shown.step]
    count = sum(1 for question in step_questions if answers.get(question.key))
    title = f"Ihre Angaben in Schritt {shown.step.schritt_id} · {count} von {len(step_questions)} beantwortet"
    with st.expander(title):
        for question in step_questions:
            column_text, column_button = st.columns([5, 1], vertical_alignment="center")
            marker = "**→** " if question is shown else ""
            column_text.markdown(f"{marker}{question.text}: {answers.get(question.key) or '_leer gelassen_'}")
            column_button.button("Bearbeiten", key=f"fragebogen_edit_{question.key}", disabled=question is shown,
                                 on_click=_move, args=(shown, questions.index(question)), width="stretch")


def _widget_key(question: InputQuestion) -> str:
    return f"fragebogen_{question.key}"


def _move(question: InputQuestion | None, target: int, view: str = QUESTION) -> None:
    """Saves the shown answer (None = skip without saving), then shows question `target` or another view."""
    if question is not None:
        _save(question, st.session_state.get(_widget_key(question), ""))
    st.session_state.fragebogen_index = target
    _show(view)


def _show(view: str) -> None:
    st.session_state.fragebogen_view = view
    _persist()


def _persist() -> None:
    """Writes answers, position and view of this Fall to the answer store."""
    progress = {"answers": st.session_state.fragebogen_answers, "index": st.session_state.fragebogen_index,
                "view": st.session_state.fragebogen_view}
    st.session_state.fragebogen_saved = save_progress(st.session_state.fragebogen_fall_id, progress)


def _save(question: InputQuestion, text: str) -> None:
    answers = st.session_state.fragebogen_answers
    if text.strip():
        answers[question.key] = text.strip()
    else:
        answers.pop(question.key, None)


def _fill_demo(questions: list[InputQuestion]) -> None:
    """Fills in what the demo case GA Weissenstein says; the map then shows which stations it covers."""
    st.session_state.fragebogen_answers.update(demo_answers(questions))
    _persist()


def _hand_over(questions: list[InputQuestion]) -> None:
    """Puts the answers into the chat as the first message; the conversation page sends them right away."""
    st.session_state.messages = []
    st.session_state.result = None
    st.session_state.pending_prompt = steckbrief(questions, st.session_state.fragebogen_answers)
    go_to(CONVERSATION)


def _method_step(path: Path, position: int, item: dict) -> MethodStep:
    try:
        return MethodStep(
            schritt_id=item["id"], titel=item["titel"], titel_fahrplan=item.get("titel_fahrplan") or item["titel"],
            phase=item["phase"], ebene=item.get("ebene") or "", design_thinking=item.get("design_thinking_phase") or "",
            vorbedingung=item.get("vorbedingung") or "", inputs=tuple(str(text) for text in item["inputs"]))
    except (KeyError, TypeError) as error:
        raise ValueError(f"{path}, step {position}: {error!r}") from error
