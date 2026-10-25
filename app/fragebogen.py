"""Methoden-Fragebogen: the inputs of the KI-4-KMU Methodenkatalog, one question per page along the Fahrplan
(data in content/methodenkatalog_inputs.json, decisions in .claude/mrs/63-methoden-fragebogen/spec.md)."""
import json
from dataclasses import dataclass
from html import escape
from pathlib import Path

import streamlit as st

import fahrplan
import style
from answer_store import load_progress, new_fall_id, save_progress
from auth import Account, cognito_auth, render_login_page
from fahrplan import IN_DEPTH, SIMPLIFIED, VARIANT_LABELS
from session import CONVERSATION, FRAGEBOGEN, START, go_to

INPUTS_PATH = Path(__file__).resolve().parent.parent / "content" / "methodenkatalog_inputs.json"
ANSWER_HELP = "Stichworte genügen. Wissen Sie es nicht, lassen Sie das Feld leer und klicken Sie auf «Weiter»."
FALL_PARAM = "fall"  # ?fall=<id> reopens a saved Fall
SAVED_NOTE = "Ihre Angaben werden laufend gespeichert. Mit dem Link in der Adresszeile machen Sie später weiter."
UNSAVED_NOTE = "Speichern ist gerade nicht möglich. Ihre Angaben bleiben erhalten, solange dieses Fenster offen ist."
GROUP_PICKER, STEP_PICKER = "fragebogen_group_picker", "fragebogen_step_picker"
INTRO = ("Pythia fragt die Angaben ab, die der KI-4-KMU-Methodenkatalog pro Methodenschritt braucht, "
         "in der Reihenfolge des Fahrplans. Jede Frage dürfen Sie leer lassen.")


@dataclass(frozen=True)
class MethodStep:
    """One Methodenschritt of the catalogue with the inputs its onepager lists."""
    schritt_id: str
    titel: str
    phase: str
    ebene: str
    design_thinking: str
    vorbedingung: str
    inputs: tuple[str, ...]
    nur_vertieft: bool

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


def in_depth_only_ids(steps: list[MethodStep]) -> set[str]:
    """Steps flagged nur_vertieft plus those the Fahrplan leaves out of the simplified variant (as tab
    «Fahrplan & Rollen» does); without the ontology only the flag counts."""
    flagged = {step.schritt_id for step in steps if step.nur_vertieft}
    try:
        return flagged | {step.schritt_id for step in fahrplan.load_steps() if not step.in_variant(SIMPLIFIED)}
    except (OSError, ValueError, KeyError, fahrplan.MethodDataMissing):
        return flagged


def questions_for(steps: list[MethodStep], variant: str, in_depth_only: set[str]) -> list[InputQuestion]:
    """One question per distinct input, at the first step that lists it; the simplified variant skips
    in-depth-only steps."""
    questions, seen = [], set()
    for step in steps:
        if variant == SIMPLIFIED and step.schritt_id in in_depth_only:
            continue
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


def steckbrief(questions: list[InputQuestion], answers: dict[str, str], variant: str) -> str:
    """Answered inputs grouped by Methodenschritt, as the first chat message to Pythia."""
    lines = [f"Angaben aus dem Methoden-Fragebogen (KI-4-KMU-Methodenkatalog, {VARIANT_LABELS[variant]}). "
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


def restore_fall() -> None:
    """Once per session: a ?fall= link reopens the saved progress on the Fragebogen page. With login on, the
    account decides the Fall, so a link opens nothing."""
    if st.session_state.fragebogen_fall_checked:
        return
    st.session_state.fragebogen_fall_checked = True
    fall_id = st.query_params.get(FALL_PARAM)
    progress = load_progress(fall_id) if fall_id and cognito_auth() is None else None
    if progress is not None:
        _open_fall(fall_id, progress)
        go_to(FRAGEBOGEN)


def render_fragebogen_page() -> None:
    auth = cognito_auth()
    account = st.session_state.account
    if auth and account is None:
        render_login_page(auth)
        return
    try:
        steps = load_method_steps()
    except (OSError, ValueError) as error:
        st.error(f"Die Fragen des Methodenkatalogs konnten nicht geladen werden: {error}")
        return
    if account and st.session_state.fragebogen_fall_id != account.fall_id:  # just signed in
        _open_fall(account.fall_id, load_progress(account.fall_id))
    questions = _current_questions(steps)
    if not st.session_state.fragebogen_fall_id:
        st.session_state.fragebogen_fall_id = new_fall_id()
    if account is None:
        st.query_params[FALL_PARAM] = st.session_state.fragebogen_fall_id

    st.title("Methoden-Fragebogen", anchor=False)
    if account:
        _render_account(account)
    st.caption(SAVED_NOTE if st.session_state.fragebogen_saved else UNSAVED_NOTE)
    st.radio("Variante", (SIMPLIFIED, IN_DEPTH), format_func=VARIANT_LABELS.get, horizontal=True,
             key="fragebogen_variant", on_change=_keep_position, args=(steps,))
    index = min(st.session_state.fragebogen_index, len(questions))
    if index == len(questions):
        _render_summary(questions)
    else:
        _render_question(questions, index)


def _open_fall(fall_id: str | None, progress: dict | None) -> None:
    """Puts the saved answers, position and variant of a Fall into the session; no progress = an empty Fall."""
    progress = progress or {}
    st.session_state.fragebogen_fall_id = fall_id
    st.session_state.fragebogen_answers = {str(key): str(text) for key, text in progress.get("answers", {}).items()}
    st.session_state.fragebogen_index = max(0, int(progress.get("index", 0)))
    if progress.get("variant") in VARIANT_LABELS:
        st.session_state.fragebogen_variant = progress["variant"]


def _render_account(account: Account) -> None:
    text_column, button_column = st.columns([5, 1], vertical_alignment="center")
    text_column.caption(f"Angemeldet: {account.company} · {account.email}")
    button_column.button("Abmelden", on_click=_sign_out, width="stretch")


def _sign_out() -> None:
    """Drops the account and its answers from the session, so the next company on this device sees none."""
    st.session_state.account = None
    _open_fall(None, None)
    go_to(START)


def progress_label(index: int, questions: list[InputQuestion], answers: dict[str, str]) -> str:
    """"Frage 3 von 98 · 2 beantwortet"."""
    answered = sum(1 for question in questions if answers.get(question.key))
    return f"Frage {index + 1} von {len(questions)} · {answered} beantwortet"


def _render_question(questions: list[InputQuestion], index: int) -> None:
    question = questions[index]
    step = question.step
    answers = st.session_state.fragebogen_answers
    if index == 0:
        st.caption(INTRO)
    _render_roadmap(questions, question)
    st.markdown(f'<p class="fhnw-progress-text">{escape(progress_label(index, questions, answers))}</p>',
                unsafe_allow_html=True)
    st.markdown(style.eyebrow(step.context), unsafe_allow_html=True)
    st.subheader(f"{step.schritt_id} {step.titel}", anchor=False)
    if step.vorbedingung:
        st.caption(f"Vorbedingung laut Methodenkatalog: {step.vorbedingung}")
    st.text_area(question.text, value=answers.get(question.key, ""), key=_widget_key(question), help=ANSWER_HELP,
                 placeholder="Ihre Angaben (optional)")

    back_column, skip_column, next_column = st.columns(3)
    back_column.button("Zurück", on_click=_move, args=(question, index - 1), width="stretch")
    skip_column.button("Überspringen", on_click=_move, args=(None, index + 1), width="stretch")
    is_last = index == len(questions) - 1
    next_column.button("Zur Übersicht" if is_last else "Weiter", type="primary", on_click=_move,
                       args=(question, index + 1), width="stretch")
    _render_step_answers(questions, question)


def _render_summary(questions: list[InputQuestion]) -> None:
    answers = st.session_state.fragebogen_answers
    answered = [question for question in questions if answers.get(question.key)]
    _render_roadmap(questions, None)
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
    back_column.button("Zurück zur letzten Frage", on_click=_move, args=(None, len(questions) - 1), width="stretch")
    send_column.button("An Pythia übergeben", type="primary", disabled=not answered, on_click=_hand_over,
                       args=(questions,), width="stretch")


def _render_roadmap(questions: list[InputQuestion], shown: InputQuestion | None) -> None:
    """The Fahrplan groups and the steps of the shown group; a click jumps to the first question there.
    The summary (shown = None) offers the groups only."""
    st.session_state[GROUP_PICKER] = shown.step.group if shown else None
    st.pills("Fahrplan", groups_in_order(questions), key=GROUP_PICKER, on_change=_jump,
             args=(questions, shown, GROUP_PICKER))
    if shown is None:
        return
    titles = {question.step.schritt_id: question.step.titel for question in questions}
    group_step_ids = list(dict.fromkeys(question.step.schritt_id for question in questions
                                        if question.step.group == shown.step.group))
    st.session_state[STEP_PICKER] = shown.step.schritt_id
    st.pills("Methodenschritt", group_step_ids, key=STEP_PICKER, on_change=_jump,
             args=(questions, shown, STEP_PICKER), help=" · ".join(f"{i} {titles[i]}" for i in group_step_ids))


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


def _current_questions(steps: list[MethodStep]) -> list[InputQuestion]:
    return questions_for(steps, st.session_state.fragebogen_variant, in_depth_only_ids(steps))


def _widget_key(question: InputQuestion) -> str:
    return f"fragebogen_{question.key}"


def _move(question: InputQuestion | None, target: int) -> None:
    """Saves the shown answer (None = skip without saving), then goes to `target`; before the first question
    lies the start page."""
    if question is not None:
        _save(question, st.session_state.get(_widget_key(question), ""))
    if target < 0:
        go_to(START)
    else:
        st.session_state.fragebogen_index = target
    _persist()


def _persist() -> None:
    """Writes answers, position and variant of this Fall to the answer store."""
    progress = {"answers": st.session_state.fragebogen_answers, "index": st.session_state.fragebogen_index,
                "variant": st.session_state.fragebogen_variant}
    st.session_state.fragebogen_saved = save_progress(st.session_state.fragebogen_fall_id, progress)


def _jump(questions: list[InputQuestion], shown: InputQuestion | None, picker: str) -> None:
    """Saves the shown answer and goes to the first question of the picked group or step; a deselect does nothing."""
    picked = st.session_state[picker]
    target = next((position for position, question in enumerate(questions)
                   if picked in (question.step.group, question.step.schritt_id)), None)
    if target is not None:
        _move(shown, target)


def _save(question: InputQuestion, text: str) -> None:
    answers = st.session_state.fragebogen_answers
    if text.strip():
        answers[question.key] = text.strip()
    else:
        answers.pop(question.key, None)


def _keep_position(steps: list[MethodStep]) -> None:
    """After a variant switch, stay on the shown question, or on the next one the new variant still has."""
    previous = questions_for(steps, _other_variant(st.session_state.fragebogen_variant), in_depth_only_ids(steps))
    index = st.session_state.fragebogen_index
    if index < len(previous):  # the summary stays the summary
        keys = [question.key for question in _current_questions(steps)]
        following = (question.key for question in previous[index:] if question.key in keys)
        st.session_state.fragebogen_index = next((keys.index(key) for key in following), len(keys))
    _persist()


def _other_variant(variant: str) -> str:
    return IN_DEPTH if variant == SIMPLIFIED else SIMPLIFIED


def _hand_over(questions: list[InputQuestion]) -> None:
    """Puts the answers into the chat as the first message; the conversation page sends them right away."""
    st.session_state.messages = []
    st.session_state.result = None
    st.session_state.pending_prompt = steckbrief(questions, st.session_state.fragebogen_answers,
                                                 st.session_state.fragebogen_variant)
    go_to(CONVERSATION)


def _method_step(path: Path, position: int, item: dict) -> MethodStep:
    try:
        return MethodStep(
            schritt_id=item["id"], titel=item["titel"], phase=item["phase"], ebene=item.get("ebene") or "",
            design_thinking=item.get("design_thinking_phase") or "", vorbedingung=item.get("vorbedingung") or "",
            inputs=tuple(str(text) for text in item["inputs"]), nur_vertieft=bool(item.get("nur_vertieft")))
    except (KeyError, TypeError) as error:
        raise ValueError(f"{path}, step {position}: {error!r}") from error
