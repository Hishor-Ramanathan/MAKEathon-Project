"""Conversation page: chat on the left, results on the right; every message goes to the Pythia runtime."""
import time
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path

import streamlit as st

import style
from backend import PythiaResult, call_pythia
from quickcheck import Question, quickcheck_payload
from results import render_results
from voice import VoiceError, dictation_enabled, transcribe

GREETING = ("Beschreiben Sie Ihr Unternehmen: Branche, Grösse, Kundschaft, wichtige Abläufe, "
            "welche Daten Sie haben und wo heute der Schuh drückt.")
SPEAKERS = {"user": "KMU", "assistant": "Pythia"}
AVATAR_DIR = Path(__file__).resolve().parent / "static" / "img"
AVATARS = {"user": str(AVATAR_DIR / "avatar-kmu.svg"), "assistant": str(AVATAR_DIR / "avatar-pythia.svg")}
# The runtime reports no progress; these offsets (seconds) only mirror its typical run of about
# 110 s with the guardrail (review 24.10.).
PROGRESS_STEPS = (("Intake", 0), ("Reifegrad", 20), ("Empfehlung", 50), ("Business Case", 85))
WAITING_LABEL = "Pythia analysiert Ihr Unternehmen … rund 2 Minuten"
TRANSCRIBING_LABEL = "Ihr Diktat wird in Text umgewandelt …"
DICTATION_HINT = "Diktiert, bitte kurz prüfen und bei Bedarf korrigieren:"
DICTATION_PRIVACY = "Die Aufnahme geht nur zur Umwandlung in Text an AWS und wird von Pythia nicht gespeichert."
POLL_INTERVAL_S = 0.5


def render_conversation_page(questions: list[Question]) -> None:
    st.title("Ihre KI-Beratung", anchor=False)
    chat_column, result_column = st.columns([2, 3], gap="large")
    # Results first: while the chat waits up to two minutes, the right column already shows something.
    with result_column:
        render_results(st.session_state.result, steckbrief(st.session_state.messages))
    with chat_column:
        _render_chat(questions)


def conversation_prompt(messages: list[dict]) -> str:
    """The runtime keeps no memory, so every call carries the whole conversation."""
    if len(messages) == 1:
        return messages[0]["content"]
    turns = "\n\n".join(f"{SPEAKERS[message['role']]}: {message['content']}" for message in messages)
    return f"Bisheriges Gespräch (die letzte Nachricht ist neu):\n\n{turns}"


def conversation_payload(messages: list[dict], session_id: str, quickcheck: dict | None) -> dict:
    payload = {"prompt": conversation_prompt(messages), "session_id": session_id}
    if quickcheck:
        payload["quickcheck"] = quickcheck
    return payload


def assistant_reply(antwort: dict) -> str:
    reply = antwort.get("ergebnis", "")
    open_questions = antwort.get("offene_fragen") or []
    if open_questions:
        reply += "\n\n**Offene Fragen:**\n" + "\n".join(f"- {question}" for question in open_questions)
    return reply


def failure_reply(error: str) -> str:
    return (f"Die Live-Runtime hat nicht geantwortet ({error}). "
            "Angezeigt wird deshalb die Beispielantwort GA Weissenstein.")


def steckbrief(messages: list[dict]) -> str:
    """The first user message describes the company."""
    return next((message["content"] for message in messages if message["role"] == "user"), "")


def _render_chat(questions: list[Question]) -> None:
    messages = st.session_state.messages
    history = st.container(height=520)
    with history:
        _chat_message("assistant", GREETING)
        for message in messages:
            _chat_message(message["role"], message["content"])

    draft_slot = st.container()
    dictation = dictation_enabled(st.session_state.live_runtime)
    entered = st.chat_input("Ihre Nachricht an Pythia: tippen oder diktieren" if dictation
                            else "Ihre Nachricht an Pythia", accept_audio=dictation)
    typed = _take_input(entered)
    with draft_slot:
        _render_dictation_draft()
    new_message = st.session_state.pending_prompt or typed
    st.session_state.pending_prompt = None
    if not new_message:
        return

    messages.append({"role": "user", "content": new_message})
    with history:
        _chat_message("user", new_message)
    quickcheck = quickcheck_payload(questions, st.session_state.answers)
    payload = conversation_payload(messages, st.session_state.session_id, quickcheck)
    result = _call_with_progress(payload, use_mock=not st.session_state.live_runtime)
    st.session_state.result = result
    reply = failure_reply(result.error) if result.error else assistant_reply(result.antwort)
    messages.append({"role": "assistant", "content": reply})
    st.rerun()


def _take_input(entered) -> str | None:
    """Typed text goes straight to Pythia; a recording becomes a draft the user checks first (issue #50)."""
    if entered is None or isinstance(entered, str):
        return entered
    if entered.audio is None:
        return entered.text or None
    waiting = st.empty()
    waiting.markdown(style.spinner(TRANSCRIBING_LABEL), unsafe_allow_html=True)
    try:
        dictated = transcribe(entered.audio.getvalue())
    except VoiceError as error:
        st.session_state.dictation_draft = None
        st.warning(str(error))
        return entered.text or None
    finally:
        waiting.empty()
    draft = f"{entered.text.strip()} {dictated}".strip() if entered.text else dictated
    st.session_state.dictation_draft = draft
    st.session_state.dictation_text = draft
    return None


def _render_dictation_draft() -> None:
    if not st.session_state.dictation_draft:
        return
    st.caption(DICTATION_HINT)
    st.text_area("Diktierter Text", key="dictation_text", label_visibility="collapsed", height=120)
    send_column, discard_column = st.columns(2)
    send_column.button("An Pythia senden", type="primary", on_click=_send_dictation, width="stretch")
    discard_column.button("Verwerfen", on_click=_discard_dictation, width="stretch")
    st.caption(DICTATION_PRIVACY)


def _send_dictation() -> None:
    text = (st.session_state.get("dictation_text") or "").strip()
    st.session_state.dictation_draft = None
    st.session_state.pending_prompt = text or None


def _discard_dictation() -> None:
    st.session_state.dictation_draft = None


def _chat_message(role: str, text: str) -> None:
    st.chat_message(role, avatar=AVATARS[role]).markdown(text)


def _call_with_progress(payload: dict, use_mock: bool) -> PythiaResult:
    """Runs the call in a worker thread so the waiting view can tick; only this thread touches Streamlit."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(call_pythia, payload, use_mock)
        waiting = st.empty()
        start = time.monotonic()
        while not future.done():
            waiting.markdown(waiting_markup(time.monotonic() - start), unsafe_allow_html=True)
            time.sleep(POLL_INTERVAL_S)
        waiting.empty()
        return future.result()


def current_step(elapsed_s: float) -> int:
    return max(i for i, (_, offset) in enumerate(PROGRESS_STEPS) if elapsed_s >= offset)


def progress_text(elapsed_s: float) -> str:
    """31 s -> "Schritt 2 von 4 · Reifegrad · 31 s"."""
    step = current_step(elapsed_s)
    return f"Schritt {step + 1} von {len(PROGRESS_STEPS)} · {PROGRESS_STEPS[step][0]} · {elapsed_s:.0f} s"


def waiting_markup(elapsed_s: float) -> str:
    """FHNW spinner, the four pipeline steps as segments and what Pythia is doing right now."""
    return (style.spinner(WAITING_LABEL)
            + style.step_segments([name for name, _ in PROGRESS_STEPS], current_step(elapsed_s))
            + f'<p class="fhnw-progress-text">{escape(progress_text(elapsed_s))}</p>')
