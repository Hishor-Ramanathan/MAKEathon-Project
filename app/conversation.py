"""Conversation page: chat on the left, results on the right; every message goes to the Pythia runtime."""
import time
from concurrent.futures import ThreadPoolExecutor

import streamlit as st

from backend import PythiaResult, call_pythia
from quickcheck import Question, quickcheck_payload
from results import render_results

GREETING = ("Beschreiben Sie Ihr Unternehmen: Branche, Grösse, Kundschaft, wichtige Abläufe, "
            "welche Daten Sie haben und wo heute der Schuh drückt.")
SPEAKERS = {"user": "KMU", "assistant": "Pythia"}
# The runtime reports no progress; these offsets (seconds) only mirror its typical 2-minute run.
PROGRESS_STEPS = (("Intake", 0), ("Reifegrad", 20), ("Empfehlung", 45), ("Business Case", 90))
POLL_INTERVAL_S = 0.5


def render_conversation_page(questions: list[Question]) -> None:
    st.title("Ihre KI-Beratung")
    chat_column, result_column = st.columns([2, 3], gap="large")
    with chat_column:
        _render_chat(questions)
    with result_column:
        render_results(st.session_state.result, steckbrief(st.session_state.messages))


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


def steckbrief(messages: list[dict]) -> str:
    """The first user message describes the company."""
    return next((message["content"] for message in messages if message["role"] == "user"), "")


def _render_chat(questions: list[Question]) -> None:
    messages = st.session_state.messages
    history = st.container(height=520)
    with history:
        st.chat_message("assistant").markdown(GREETING)
        for message in messages:
            st.chat_message(message["role"]).markdown(message["content"])

    typed = st.chat_input("Ihre Nachricht an Pythia")
    new_message = st.session_state.pending_prompt or typed
    st.session_state.pending_prompt = None
    if not new_message:
        return

    messages.append({"role": "user", "content": new_message})
    history.chat_message("user").markdown(new_message)
    quickcheck = quickcheck_payload(questions, st.session_state.answers)
    result = _call_with_progress(conversation_payload(messages, st.session_state.session_id, quickcheck))
    st.session_state.result = result
    messages.append({"role": "assistant", "content": assistant_reply(result.antwort)})
    st.rerun()


def _call_with_progress(payload: dict) -> PythiaResult:
    """Runs the call in a worker thread so the status box can tick; only this thread touches Streamlit."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(call_pythia, payload)
        with st.status("Pythia analysiert Ihr Unternehmen … (1–2 Minuten)", expanded=True) as status:
            steps = st.empty()
            start = time.monotonic()
            while not future.done():
                steps.markdown(_progress_markdown(time.monotonic() - start))
                time.sleep(POLL_INTERVAL_S)
            status.update(label="Analyse abgeschlossen", state="complete", expanded=False)
        return future.result()


def _progress_markdown(elapsed_s: float) -> str:
    current = max(i for i, (_, offset) in enumerate(PROGRESS_STEPS) if elapsed_s >= offset)
    lines = []
    for i, (name, _) in enumerate(PROGRESS_STEPS):
        icon = ":material/check_circle:" if i < current else (
            ":material/pending:" if i == current else ":material/radio_button_unchecked:")
        lines.append(f"{icon} {'**' + name + '**' if i == current else name}")
    return "  \n".join(lines)
