"""Quick-Check: one question per dimension on one page, each answer worth 1, 3 or 5 (content/quickcheck.json)."""
import json
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

from demo_case import QUICKCHECK_ANSWERS, STECKBRIEF
from session import CONVERSATION, QUICKCHECK_RUN, START, go_to, start_run

QUICKCHECK_PATH = Path(__file__).resolve().parent.parent / "content" / "quickcheck.json"
DEMO_LABEL = "Demo: GA Weissenstein ausfüllen"
EVALUATION_REQUEST = ("Ich habe den Quick-Check ausgefüllt. Bitte werten Sie ihn aus und zeigen Sie die nächsten "
                      "Schritte.")


@dataclass(frozen=True)
class AnswerOption:
    text: str
    wert: int


@dataclass(frozen=True)
class Question:
    id: str
    dimension: str
    frage: str
    schritt_id: str
    antworten: tuple[AnswerOption, ...]


def load_questions(path: Path = QUICKCHECK_PATH) -> list[Question]:
    """Raises ValueError naming the broken question, so a slip in the content file is quick to find."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"{path}: expected a non-empty list of questions")
    return [_question(path, position, item) for position, item in enumerate(raw, 1)]


def dimensions_in_order(questions: list[Question]) -> list[str]:
    return list(dict.fromkeys(question.dimension for question in questions))


def quickcheck_payload(questions: list[Question], answers: dict[str, int]) -> dict[str, list[int]] | None:
    """{Dimension: [values]} as maturity_score expects it; None until every question is answered."""
    if any(question.id not in answers for question in questions):
        return None
    payload: dict[str, list[int]] = {}
    for question in questions:
        payload.setdefault(question.dimension, []).append(answers[question.id])
    return payload


def answers_from_payload(questions: list[Question], quickcheck: dict[str, list[int]]) -> dict[str, int]:
    """Inverse of quickcheck_payload: the n-th value of a dimension answers its n-th question."""
    answers = {}
    for dimension in dimensions_in_order(questions):
        dimension_questions = [question for question in questions if question.dimension == dimension]
        values = quickcheck.get(dimension, [])
        if len(values) != len(dimension_questions):
            raise ValueError(f"{dimension}: {len(values)} values for {len(dimension_questions)} questions")
        answers.update({question.id: value for question, value in zip(dimension_questions, values)})
    return answers


def quickcheck_prompt(questions: list[Question], answers: dict[str, int]) -> str:
    """The first chat message after «Auswertung starten»: the answers in words, by dimension, so Pythia starts
    right away and the chat shows what was answered; the values also travel as the quickcheck payload."""
    lines = [EVALUATION_REQUEST]
    for dimension in dimensions_in_order(questions):
        lines.append(f"\n{dimension}")
        for question in (question for question in questions if question.dimension == dimension):
            chosen = next((option.text for option in question.antworten if option.wert == answers.get(question.id)),
                          "keine Antwort")
            lines.append(f"- {question.frage} {chosen}")
    return "\n".join(lines)


def render_quickcheck_page(questions: list[Question]) -> None:
    """All questions on one page (one per dimension): answer, then «Auswertung starten»."""
    st.title("Quick-Check", anchor=False)
    st.button(DEMO_LABEL, on_click=_fill_demo, args=(questions,))
    for question in questions:
        _render_question(question)

    answered = sum(question.id in st.session_state.answers for question in questions)
    st.markdown(f'<p class="fhnw-progress-text">{progress_label(answered, len(questions))}</p>',
                unsafe_allow_html=True)
    back_column, next_column = st.columns(2)
    back_column.button("Zurück", on_click=go_to, args=(START,), width="stretch", key="quickcheck_back")
    next_column.button("Auswertung starten", type="primary", disabled=answered < len(questions),
                       on_click=_finish, args=(questions,), width="stretch")


def progress_label(answered: int, total: int) -> str:
    """"4 von 6 Fragen beantwortet"."""
    return f"{answered} von {total} Fragen beantwortet"


def _render_question(question: Question) -> None:
    answers = st.session_state.answers
    texts = [option.text for option in question.antworten]
    stored = next((i for i, option in enumerate(question.antworten) if option.wert == answers.get(question.id)), None)
    choice = st.radio(f"**{question.dimension}** · {question.frage}", texts, index=stored,
                      key=f"quickcheck_{question.id}")
    if choice is not None:
        answers[question.id] = question.antworten[texts.index(choice)].wert


def _finish(questions: list[Question]) -> None:
    """Starts the evaluation: the conversation page sends the waiting prompt at once, so nobody has to type first.
    The demo button has already queued the GAW Steckbrief; otherwise the answers become the first message."""
    start_run(QUICKCHECK_RUN)
    if not st.session_state.pending_prompt:
        st.session_state.messages = []
        st.session_state.result = None
        st.session_state.pending_prompt = quickcheck_prompt(questions, st.session_state.answers)
    go_to(CONVERSATION)


def _fill_demo(questions: list[Question]) -> None:
    """Answers every question as case R1 (GA Weissenstein); «Auswertung starten» then sends the GAW Steckbrief
    with these answers."""
    st.session_state.answers = answers_from_payload(questions, QUICKCHECK_ANSWERS)
    for question in questions:
        chosen = next(option for option in question.antworten if option.wert == st.session_state.answers[question.id])
        st.session_state[f"quickcheck_{question.id}"] = chosen.text
    st.session_state.messages = []
    st.session_state.result = None
    st.session_state.pending_prompt = STECKBRIEF


def _question(path: Path, position: int, item: dict) -> Question:
    try:
        options = tuple(AnswerOption(option["text"], int(option["wert"])) for option in item["antworten"])
        return Question(item["id"], item["dimension"], item["frage"], item.get("schritt_id", ""), options)
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{path}, question {position}: {error!r}") from error
