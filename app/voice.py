"""Dictation (issue #50): the chat input records audio, a speech-to-text service turns it into text.

With PYTHIA_STT_URL set (Hishor's faster-whisper on server one, OpenAI-compatible, e.g. http://127.0.0.1:2022)
the WAV goes there; otherwise Amazon Transcribe Streaming.

st.chat_input(accept_audio=True) delivers a 16 kHz mono WAV; Transcribe Streaming takes the raw PCM.
The app keeps no audio: the bytes live only in this call. The text goes back to the user for review
before anything is sent to Pythia.
"""
import asyncio
import io
import json
import logging
import os
import urllib.request
import uuid
import wave

REGION = os.environ.get("AWS_REGION", "us-east-1")
LANGUAGE = os.environ.get("PYTHIA_DICTATION_LANGUAGE", "de-CH")  # Swiss German (de-CH), Transcribe streaming
CHUNK_BYTES = 8000  # 0.25 s of 16 kHz 16-bit mono
MAX_SECONDS = 90
STT_URL = os.environ.get("PYTHIA_STT_URL", "").rstrip("/")
STT_TIMEOUT_S = 60

logger = logging.getLogger(__name__)


class VoiceError(Exception):
    """A dictation problem already worded for the screen."""


def dictation_enabled(live_runtime: bool) -> bool:
    """On unless PYTHIA_DICTATION=0: with the live runtime, or with an own Whisper server (PYTHIA_STT_URL), which
    is no AWS call and so fine in demo mode too."""
    return os.environ.get("PYTHIA_DICTATION", "1") != "0" and (live_runtime or bool(STT_URL))


def pcm_from_wav(wav: bytes) -> tuple[bytes, int]:
    """Raw 16-bit mono PCM and its sample rate; anything else is refused with a readable message."""
    try:
        with wave.open(io.BytesIO(wav)) as recording:
            if recording.getnchannels() != 1 or recording.getsampwidth() != 2:
                raise VoiceError("Die Aufnahme hat ein unerwartetes Format (erwartet: Mono, 16 Bit).")
            if recording.getnframes() > recording.getframerate() * MAX_SECONDS:
                raise VoiceError(f"Die Aufnahme ist länger als {MAX_SECONDS} Sekunden. Bitte kürzer diktieren.")
            return recording.readframes(recording.getnframes()), recording.getframerate()
    except (wave.Error, EOFError) as error:
        raise VoiceError("Die Aufnahme konnte nicht gelesen werden.") from error


def transcribe(wav: bytes, language: str = LANGUAGE) -> str:
    """Text of the recording; raises VoiceError with a message for the screen."""
    pcm, rate = pcm_from_wav(wav)
    if not pcm:
        raise VoiceError("Die Aufnahme ist leer.")
    try:
        text = _transcribe_whisper(wav, language) if STT_URL else asyncio.run(_transcribe_stream(pcm, rate, language))
    except VoiceError:
        raise
    except Exception as error:  # noqa: BLE001 - logged with traceback, the user keeps typing
        logger.warning("Transcribe failed", exc_info=True)
        raise VoiceError(f"Die Spracherkennung hat nicht geantwortet ({type(error).__name__}). "
                         "Bitte die Nachricht tippen.") from error
    if not text.strip():
        raise VoiceError("Ich habe nichts verstanden. Bitte nochmals diktieren oder tippen.")
    return text.strip()


def _transcribe_whisper(wav: bytes, language: str) -> str:
    """POST /v1/audio/transcriptions as multipart form (OpenAI API); whisper wants "de", not "de-CH"."""
    grenze = uuid.uuid4().hex
    felder = {"model": os.environ.get("PYTHIA_STT_MODEL", "small"), "language": language.split("-")[0]}
    teile = [f'--{grenze}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{wert}\r\n'.encode()
             for name, wert in felder.items()]
    teile.append(f'--{grenze}\r\nContent-Disposition: form-data; name="file"; filename="diktat.wav"\r\n'
                 "Content-Type: audio/wav\r\n\r\n".encode() + wav + f"\r\n--{grenze}--\r\n".encode())
    anfrage = urllib.request.Request(f"{STT_URL}/v1/audio/transcriptions", data=b"".join(teile),
                                     headers={"Content-Type": f"multipart/form-data; boundary={grenze}"})
    with urllib.request.urlopen(anfrage, timeout=STT_TIMEOUT_S) as antwort:
        return json.load(antwort).get("text", "")


async def _transcribe_stream(pcm: bytes, rate: int, language: str) -> str:
    from amazon_transcribe.client import TranscribeStreamingClient
    from amazon_transcribe.handlers import TranscriptResultStreamHandler

    class FinalResults(TranscriptResultStreamHandler):
        def __init__(self, stream):
            super().__init__(stream)
            self.parts: list[str] = []

        async def handle_transcript_event(self, event):
            for result in event.transcript.results:
                if not result.is_partial and result.alternatives:
                    self.parts.append(result.alternatives[0].transcript)

    client = TranscribeStreamingClient(region=REGION, credential_resolver=_credentials())
    stream = await client.start_stream_transcription(language_code=language, media_sample_rate_hz=rate,
                                                     media_encoding="pcm")
    handler = FinalResults(stream.output_stream)

    async def send() -> None:
        for start in range(0, len(pcm), CHUNK_BYTES):
            await stream.input_stream.send_audio_event(audio_chunk=pcm[start:start + CHUNK_BYTES])
        await stream.input_stream.end_stream()

    await asyncio.gather(send(), handler.handle_events())
    return " ".join(handler.parts)


def _credentials():
    """The boto3 credential chain (AWS_PROFILE, env, instance role), handed to the CRT-based client."""
    import boto3
    from amazon_transcribe.auth import StaticCredentialResolver

    creds = boto3.Session().get_credentials()
    if creds is None:
        raise VoiceError("Keine AWS-Credentials für die Spracherkennung. Bitte die Nachricht tippen.")
    frozen = creds.get_frozen_credentials()
    return StaticCredentialResolver(access_key_id=frozen.access_key, secret_access_key=frozen.secret_key,
                                    session_token=frozen.token)
