"""Methoden-Fragebogen (vertiefte Variante): the Unternehmensebene as a metro map, the Kernfragen below it
(content/fragebogen_kern.json); a click on a station opens the inputs of that Methodenschritt, one question per
page (data in content/methodenkatalog_inputs.json, decisions in .claude/mrs/63-methoden-fragebogen/spec.md)."""
import json
from dataclasses import dataclass
from html import escape
from pathlib import Path

import streamlit as st

import style
from answer_store import load_progress, new_fall_id, save_progress
from auth import cognito_auth, render_login_page
from metro_map import map_nodes, render_metro_map
from session import CONVERSATION, FRAGEBOGEN, IN_DEPTH_RUN, go_to, start_run
from voice import VoiceError, dictation_enabled, transcribe

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content"
INPUTS_PATH = CONTENT_DIR / "methodenkatalog_inputs.json"
DEMO_PATH = CONTENT_DIR / "fragebogen_demo_gaw.json"
REQUIRED_PATH = CONTENT_DIR / "fragebogen_pflicht.json"
SENTENCES_PATH = CONTENT_DIR / "fragebogen_fragen.json"
CORE_PATH = CONTENT_DIR / "fragebogen_kern.json"
CORE, QUESTION, SUMMARY = "kern", "frage", "uebersicht"  # CORE: Fahrplan map with the Kernfragen below
PYTHIA_LEVEL = "Unternehmensebene"  # Pythia prepares only this level; the later ones are workshops
CORE_INTRO = ("Diese Fragen reichen Pythia für eine gute Beratung. Stichworte genügen; Pflicht sind nur die "
              "Angaben, die jedes Unternehmen hat.")
DEMO_LABEL = "Demo: GA Weissenstein ausfüllen"
RESET_LABEL = "Von vorne beginnen"
ANSWER_HELP = "Stichworte genügen. Wissen Sie es nicht, lassen Sie das Feld leer und klicken Sie auf «Weiter»."
REQUIRED_HELP = "Pflichtfrage: Diese Angabe hat jedes Unternehmen. Stichworte genügen."
DICTATION_LABEL = "Antwort diktieren"
REQUIRED_ERROR = "Diese Frage ist Pflicht. Bitte füllen Sie sie aus, Stichworte genügen."
FALL_PARAM = "fall"  # ?fall=<id> reopens a saved Fall
SAVED_NOTE = "Ihre Angaben werden laufend gespeichert. Mit dem Link in der Adresszeile machen Sie später weiter."
UNSAVED_NOTE = "Speichern ist gerade nicht möglich. Ihre Angaben bleiben erhalten, solange dieses Fenster offen ist."
INTRO = ("Die Unternehmensebene der KI-4-KMU-Methode: Jede Station ist ein Methodenschritt. Klicken Sie auf eine "
         "Station, um alle ihre Fragen zu beantworten, oder füllen Sie unten nur die Kernfragen aus. Prozess- und "
         "Aufgabenebene folgen im Workshop.")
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
    text: str  # the input as the catalogue names it; Pythia gets this name
    step: MethodStep
    pflicht: bool = False  # every company has this answer (content/fragebogen_pflicht.json)
    frage: str = ""  # the short question the SME reads (content/fragebogen_fragen.json)

    @property
    def label(self) -> str:
        return self.frage or self.text


def load_method_steps(path: Path = INPUTS_PATH) -> list[MethodStep]:
    """Raises ValueError naming the broken step, so a slip in the content file is quick to find."""
    raw = json.loads(path.read_text(encoding="utf-8")).get("schritte")
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"{path}: expected a non-empty list «schritte»")
    return [_method_step(path, position, item) for position, item in enumerate(raw, 1)]


def method_questions() -> tuple[list[MethodStep], list[InputQuestion], frozenset[str]]:
    """Steps, questions and Kernfragen of the Unternehmensebene; the content files are checked against all steps."""
    steps = load_method_steps()
    own = [step for step in steps if step.ebene == PYTHIA_LEVEL]
    return own, questions_for(own, required_keys(steps), question_sentences(steps)), core_keys(steps)


def questions_for(steps: list[MethodStep], required: frozenset[str] = frozenset(),
                  sentences: dict[str, str] | None = None) -> list[InputQuestion]:
    """One question per distinct input, at the first step that lists it; keys in `required` are Pflicht,
    `sentences` maps a key to the question the SME reads."""
    questions, seen = [], set()
    for step in steps:
        for text in step.inputs:
            key = input_key(text)
            if key not in seen:
                seen.add(key)
                questions.append(InputQuestion(key, text, step, key in required, (sentences or {}).get(key, "")))
    return questions


def question_sentences(steps: list[MethodStep], path: Path = SENTENCES_PATH) -> dict[str, str]:
    """Key -> short question; raises ValueError when an input has none or a sentence names no input."""
    raw = json.loads(path.read_text(encoding="utf-8"))["fragen"]
    sentences = {input_key(text): frage for text, frage in raw.items()}
    inputs = {input_key(text) for step in steps for text in step.inputs}
    if set(sentences) != inputs:
        raise ValueError(f"{path}: no question for {sorted(inputs - set(sentences))}, "
                         f"no input for {sorted(set(sentences) - inputs)}")
    return sentences


def required_keys(steps: list[MethodStep], path: Path = REQUIRED_PATH) -> frozenset[str]:
    """Keys of the Pflicht inputs; raises ValueError for a name the catalogue does not list."""
    return _catalogue_keys(steps, path, "pflicht")


def core_keys(steps: list[MethodStep], path: Path = CORE_PATH) -> frozenset[str]:
    """Keys of the Kernfragen shown first; raises ValueError for a name the catalogue does not list."""
    return _catalogue_keys(steps, path, "kern")


def _catalogue_keys(steps: list[MethodStep], path: Path, field: str) -> frozenset[str]:
    keys = frozenset(input_key(text) for text in json.loads(path.read_text(encoding="utf-8"))[field])
    unknown = keys - {input_key(text) for step in steps for text in step.inputs}
    if unknown:
        raise ValueError(f"{path}: no input {sorted(unknown)}")
    return keys


def missing_required(questions: list[InputQuestion], answers: dict[str, str]) -> list[InputQuestion]:
    return [question for question in questions if question.pflicht and not answers.get(question.key)]


def input_key(text: str) -> str:
    return " ".join(text.split()).casefold()


def groups_in_order(questions: list[InputQuestion]) -> list[str]:
    return list(dict.fromkeys(question.step.group for question in questions))


def demo_answers(questions: list[InputQuestion], path: Path = DEMO_PATH) -> dict[str, str]:
    """The GA Weissenstein answers of the demo file that the shown questions ask for, keyed like them; the file
    also answers the later levels, which the Unternehmensebene leaves to the workshop."""
    raw = json.loads(path.read_text(encoding="utf-8"))["antworten"]
    keys = {question.key for question in questions}
    return {input_key(text): answer for text, answer in raw.items() if input_key(text) in keys}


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
        steps, questions, core = method_questions()
    except (OSError, ValueError, KeyError) as error:
        st.error(f"Die Fragen des Methodenkatalogs konnten nicht geladen werden: {error}")
        return
    if account and st.session_state.fragebogen_fall_id != account.fall_id:  # just signed in
        _open_fall(account.fall_id, load_progress(account.fall_id))
    if not st.session_state.fragebogen_fall_id:
        st.session_state.fragebogen_fall_id = new_fall_id()
    if account is None:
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
        _render_overview(steps, questions, core, index)


def _open_fall(fall_id: str | None, progress: dict | None) -> None:
    """Puts the saved answers, position and view of a Fall into the session; no progress = an empty Fall on
    the map."""
    progress = progress or {}
    st.session_state.fragebogen_fall_id = fall_id
    st.session_state.fragebogen_answers = {str(key): str(text) for key, text in progress.get("answers", {}).items()}
    st.session_state.fragebogen_index = max(0, int(progress.get("index", 0)))
    st.session_state.fragebogen_view = progress["view"] if progress.get("view") in (QUESTION, SUMMARY) else CORE
    st.session_state.fragebogen_missing = None


def save_shown_answer() -> None:
    """Stores the answer typed into the shown question without «Weiter»; «Abmelden» in the left column calls it
    before the session is cleared."""
    state = st.session_state
    if state.page != FRAGEBOGEN or state.fragebogen_view != QUESTION or state.account is None:
        return
    _, questions, _ = method_questions()
    shown = questions[min(state.fragebogen_index, len(questions) - 1)]
    _save(shown, state.get(_widget_key(shown), ""))
    _persist()


def progress_label(index: int, questions: list[InputQuestion], answers: dict[str, str]) -> str:
    """"Frage 3 von 114 · 2 beantwortet"."""
    answered = sum(1 for question in questions if answers.get(question.key))
    return f"Frage {index + 1} von {len(questions)} · {answered} beantwortet"


def _render_overview(steps: list[MethodStep], questions: list[InputQuestion], core: frozenset[str],
                     index: int) -> None:
    """One page: the Fahrplan map to click through every Methodenschritt, below it the Kernfragen that are
    enough for Pythia. Every Kernfrage answer is saved as soon as the field loses focus."""
    answers = st.session_state.fragebogen_answers
    st.markdown(style.eyebrow("Fahrplan") + f'<p class="fhnw-lead">{escape(INTRO)}</p>', unsafe_allow_html=True)
    demo_column, summary_column, reset_column = st.columns([1.4, 1, 1])  # the demo label is longest
    demo_column.button(DEMO_LABEL, on_click=_fill_demo, args=(questions,), width="stretch")
    summary_column.button("Alle Angaben ansehen", on_click=_show, args=(SUMMARY,), width="stretch")
    reset_column.button(RESET_LABEL, on_click=_confirm_reset, width="stretch")
    current = questions[index].step.schritt_id if answers or index else None
    clicked = render_metro_map(map_nodes(steps, answered_step_ids(questions, answers), current), key="fahrplan_map")
    st.caption(LEGEND)
    step = next((step for step in steps if step.schritt_id == clicked), None)
    if step is not None:
        st.session_state.fragebogen_index = first_question_of(questions, step)
        _show(QUESTION)
        st.rerun()

    core_questions = [question for question in questions if question.key in core]
    st.subheader(f"Die {len(core_questions)} Kernfragen", anchor=False)
    st.markdown(f'<p class="fhnw-lead">{escape(CORE_INTRO)}</p>', unsafe_allow_html=True)
    for question in core_questions:
        key = _widget_key(question)
        st.session_state.setdefault(key, answers.get(question.key, ""))
        st.text_area(f"{question.label} (Pflicht)" if question.pflicht else question.label, key=key,
                     on_change=_save_typed, args=(question,),
                     help=REQUIRED_HELP if question.pflicht else ANSWER_HELP,
                     placeholder="Ihre Angaben" if question.pflicht else "Ihre Angaben (optional)")
        _render_dictation(question)
    answered = sum(1 for question in core_questions if answers.get(question.key))
    missing = missing_required(questions, answers)
    note = f" · noch {len(missing)} Pflichtfragen offen" if missing else ""
    st.markdown(f'<p class="fhnw-progress-text">{answered} von {len(core_questions)} beantwortet{note}</p>',
                unsafe_allow_html=True)
    st.button("An Pythia übergeben", type="primary", disabled=bool(missing), on_click=_hand_over,
              args=(questions,), width="stretch", key="core_send")


def _render_dictation(question: InputQuestion) -> None:
    """Microphone under an answer: the transcript is added to what is typed there, so it can be checked and
    corrected before it is handed over (as in the chat, issue #50)."""
    if not dictation_enabled(st.session_state.live_runtime):
        return
    st.audio_input(DICTATION_LABEL, key=f"diktat_{question.key}", on_change=_dictate_into, args=(question,),
                   label_visibility="collapsed")
    if error := st.session_state.pop(f"diktat_fehler_{question.key}", None):
        st.warning(error)


def _dictate_into(question: InputQuestion) -> None:
    recording = st.session_state.get(f"diktat_{question.key}")
    if recording is None:  # recording deleted
        return
    try:
        dictated = transcribe(recording.getvalue())
    except VoiceError as error:
        st.session_state[f"diktat_fehler_{question.key}"] = str(error)
        return
    key = _widget_key(question)
    text = f"{(st.session_state.get(key) or '').strip()} {dictated}".strip()
    st.session_state[key] = text
    _save(question, text)
    _persist()


def _save_typed(question: InputQuestion) -> None:
    _save(question, st.session_state.get(_widget_key(question), ""))
    _persist()


def _render_question(questions: list[InputQuestion], index: int) -> None:
    question = questions[index]
    step = question.step
    answers = st.session_state.fragebogen_answers
    st.button("Zur Karte", on_click=_move, args=(question, index, CORE))
    st.markdown(f'<p class="fhnw-progress-text">{escape(progress_label(index, questions, answers))}</p>',
                unsafe_allow_html=True)
    st.markdown(style.eyebrow(step.context), unsafe_allow_html=True)
    st.subheader(f"{step.schritt_id} {step.titel}", anchor=False)
    if step.vorbedingung:
        st.caption(f"Vorbedingung laut Methodenkatalog: {step.vorbedingung}")
    label = f"{question.label} (Pflicht)" if question.pflicht else question.label
    st.session_state.setdefault(_widget_key(question), answers.get(question.key, ""))
    st.text_area(label, key=_widget_key(question),
                 help=f"{REQUIRED_HELP if question.pflicht else ANSWER_HELP} Im Methodenkatalog: «{question.text}».",
                 placeholder="Ihre Angaben" if question.pflicht else "Ihre Angaben (optional)")
    _render_dictation(question)
    if st.session_state.fragebogen_missing == question.key:
        st.error(REQUIRED_ERROR)

    back_column, skip_column, next_column = st.columns(3)
    if index == 0:
        back_column.button("Zurück", on_click=_move, args=(question, index, CORE), width="stretch")
    else:
        back_column.button("Zurück", on_click=_move, args=(question, index - 1), width="stretch")
    is_last = index == len(questions) - 1
    target, view = (index, SUMMARY) if is_last else (index + 1, QUESTION)
    skip_column.button("Überspringen", on_click=_move, args=(None, target, view), disabled=question.pflicht,
                       help="Pflichtfragen lassen sich nicht überspringen." if question.pflicht else None,
                       width="stretch")
    next_column.button("Zur Übersicht" if is_last else "Weiter", type="primary", on_click=_move_on,
                       args=(question, target, view), width="stretch")
    _render_step_answers(questions, question)


def _render_summary(questions: list[InputQuestion]) -> None:
    answers = st.session_state.fragebogen_answers
    answered = [question for question in questions if answers.get(question.key)]
    missing = missing_required(questions, answers)
    st.subheader("Ihre Angaben", anchor=False)
    if missing:
        st.warning(f"Bevor Pythia übernimmt, fehlen noch {len(missing)} Pflichtfragen:")
        for question in missing:
            text_column, button_column = st.columns([5, 1], vertical_alignment="center")
            text_column.markdown(f"**{question.step.schritt_id}** {question.label}")
            button_column.button("Beantworten", key=f"fragebogen_required_{question.key}", on_click=_move,
                                 args=(None, questions.index(question)), width="stretch")
    st.markdown(f"{len(answered)} von {len(questions)} Fragen beantwortet, "
                f"{len(questions) - len(answered)} leer gelassen.")
    for group in groups_in_order(questions):
        group_questions = [question for question in questions if question.step.group == group]
        count = sum(1 for question in group_questions if answers.get(question.key))
        with st.expander(f"{group} · {count} von {len(group_questions)} beantwortet"):
            st.markdown("\n".join(f"- **{question.step.schritt_id}** {question.label} → "
                                  f"{answers.get(question.key) or '_leer gelassen_'}" for question in group_questions))

    back_column, send_column = st.columns(2)
    back_column.button("Zur Karte", on_click=_show, args=(CORE,), width="stretch")
    send_column.button("An Pythia übergeben", type="primary", disabled=bool(missing) or not answered,
                       on_click=_hand_over, args=(questions,), width="stretch")


def _render_step_answers(questions: list[InputQuestion], shown: InputQuestion) -> None:
    """Every question of the shown step with its answer, so a jump back shows at a glance what was entered."""
    answers = st.session_state.fragebogen_answers
    step_questions = [question for question in questions if question.step is shown.step]
    count = sum(1 for question in step_questions if answers.get(question.key))
    title = f"Ihre Angaben in Schritt {shown.step.schritt_id} · {count} von {len(step_questions)} beantwortet"
    with st.expander(title):
        for question in step_questions:
            column_text, column_button = st.columns([5, 1], vertical_alignment="center")
            label = f"**{question.label}**" if question is shown else question.label
            column_text.markdown(f"{label} → {answers.get(question.key) or '_leer gelassen_'}")
            column_button.button("Bearbeiten", key=f"fragebogen_edit_{question.key}", disabled=question is shown,
                                 on_click=_move, args=(shown, questions.index(question)), width="stretch")


def _widget_key(question: InputQuestion) -> str:
    return f"fragebogen_input_{question.key}"


def _move(question: InputQuestion | None, target: int, view: str = QUESTION) -> None:
    """Saves the shown answer (None = skip without saving), then shows question `target` or another view."""
    if question is not None:
        _save(question, st.session_state.get(_widget_key(question), ""))
    st.session_state.fragebogen_missing = None
    st.session_state.fragebogen_index = target
    _show(view)


def _move_on(question: InputQuestion, target: int, view: str) -> None:
    """«Weiter»: an empty Pflicht answer keeps the question on screen with a hint; «Zurück» and «Zur Karte»
    stay open, the summary then lists what is missing."""
    if question.pflicht and not st.session_state.get(_widget_key(question), "").strip():
        st.session_state.fragebogen_missing = question.key
        return
    _move(question, target, view)


def _show(view: str) -> None:
    st.session_state.fragebogen_view = view
    _persist()


def _persist() -> None:
    """Writes answers, position and view of this Fall to the answer store, with the signed-in company as owner."""
    progress = {"answers": st.session_state.fragebogen_answers, "index": st.session_state.fragebogen_index,
                "view": st.session_state.fragebogen_view}
    account = st.session_state.account
    st.session_state.fragebogen_saved = save_progress(st.session_state.fragebogen_fall_id, progress,
                                                      account.owner if account else None)


def _save(question: InputQuestion, text: str) -> None:
    answers = st.session_state.fragebogen_answers
    if text.strip():
        answers[question.key] = text.strip()
    else:
        answers.pop(question.key, None)


@st.dialog("Alle Angaben löschen?")
def _confirm_reset() -> None:
    """Asks before the reset, so one stray click does not empty every field."""
    st.write("Damit beginnen Sie von vorne: Alle Antworten dieses Fragebogens werden gelöscht, auch die "
             "gespeicherten. Das lässt sich nicht rückgängig machen.")
    cancel_column, confirm_column = st.columns(2)
    if cancel_column.button("Abbrechen", width="stretch"):
        st.rerun()
    if confirm_column.button("Ja, alles löschen", type="primary", on_click=_reset, width="stretch"):
        st.rerun()


def _reset() -> None:
    """Empties every answer of this Fall, here and in the store, and shows the Kernfragen again."""
    for key in [key for key in st.session_state if str(key).startswith("fragebogen_input_")]:
        del st.session_state[key]
    st.session_state.fragebogen_answers = {}
    st.session_state.fragebogen_missing = None
    st.session_state.fragebogen_index = 0
    _show(CORE)


def _fill_demo(questions: list[InputQuestion]) -> None:
    """Fills in what the demo case GA Weissenstein says; the map then shows which stations it covers."""
    demo = demo_answers(questions)
    st.session_state.fragebogen_answers.update(demo)
    for question in questions:  # shown fields take the demo text on the next run
        if question.key in demo:
            st.session_state.pop(_widget_key(question), None)
    _persist()


def _hand_over(questions: list[InputQuestion]) -> None:
    """Puts the answers into the chat as the first message; the conversation page sends them right away."""
    st.session_state.messages = []
    st.session_state.result = None
    st.session_state.pending_prompt = steckbrief(questions, st.session_state.fragebogen_answers)
    start_run(IN_DEPTH_RUN)
    go_to(CONVERSATION)


def _method_step(path: Path, position: int, item: dict) -> MethodStep:
    try:
        return MethodStep(
            schritt_id=item["id"], titel=item["titel"], titel_fahrplan=item.get("titel_fahrplan") or item["titel"],
            phase=item["phase"], ebene=item.get("ebene") or "", design_thinking=item.get("design_thinking_phase") or "",
            vorbedingung=item.get("vorbedingung") or "", inputs=tuple(str(text) for text in item["inputs"]))
    except (KeyError, TypeError) as error:
        raise ValueError(f"{path}, step {position}: {error!r}") from error
