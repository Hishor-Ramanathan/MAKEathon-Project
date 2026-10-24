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
# The runtime reports no progress; these offsets (seconds) only mirror its typical run of about
# 110 s with the guardrail (review 24.10.). The bar stops short of full until the answer is there.
PROGRESS_STEPS = (("Intake", 0), ("Reifegrad", 20), ("Empfehlung", 50), ("Business Case", 85))
EXPECTED_RUN_S = 110
MAX_PROGRESS_BEFORE_ANSWER = 0.95
POLL_INTERVAL_S = 0.5


def render_conversation_page(questions: list[Question]) -> None:
    st.title("Ihre KI-Beratung")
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
    payload = conversation_payload(messages, st.session_state.session_id, quickcheck)
    result = _call_with_progress(payload, use_mock=not st.session_state.live_runtime)
    st.session_state.result = result
    reply = failure_reply(result.error) if result.error else assistant_reply(result.antwort)
    messages.append({"role": "assistant", "content": reply})
    st.rerun()


def _call_with_progress(payload: dict, use_mock: bool) -> PythiaResult:
    """Runs the call in a worker thread so the status box can tick; only this thread touches Streamlit."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(call_pythia, payload, use_mock)
        with st.status("Pythia analysiert Ihr Unternehmen … (rund 2 Minuten)", expanded=True) as status:
            bar = st.progress(0.0)
            steps = st.empty()
            start = time.monotonic()
            while not future.done():
                elapsed_s = time.monotonic() - start
                bar.progress(progress_value(elapsed_s), text=progress_text(elapsed_s))
                steps.markdown(_progress_markdown(elapsed_s))
                time.sleep(POLL_INTERVAL_S)
            status.update(label="Analyse abgeschlossen", state="complete", expanded=False)
        return future.result()


def current_step(elapsed_s: float) -> int:
    return max(i for i, (_, offset) in enumerate(PROGRESS_STEPS) if elapsed_s >= offset)


def progress_value(elapsed_s: float) -> float:
    return min(elapsed_s / EXPECTED_RUN_S, MAX_PROGRESS_BEFORE_ANSWER)


def progress_text(elapsed_s: float) -> str:
    """31 s -> "Schritt 2 von 4 · Reifegrad · 31 s"."""
    step = current_step(elapsed_s)
    return f"Schritt {step + 1} von {len(PROGRESS_STEPS)} · {PROGRESS_STEPS[step][0]} · {elapsed_s:.0f} s"


def _progress_markdown(elapsed_s: float) -> str:
    current = current_step(elapsed_s)
    lines = []
    for i, (name, _) in enumerate(PROGRESS_STEPS):
        icon = ":material/check_circle:" if i < current else (
            ":material/pending:" if i == current else ":material/radio_button_unchecked:")
        lines.append(f"{icon} {'**' + name + '**' if i == current else name}")
    return "  \n".join(lines)
