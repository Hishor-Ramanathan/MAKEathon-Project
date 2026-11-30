"""Dictation (issue #50) without AWS: WAV handling, the on/off rule and errors worded for the screen."""
import io
import wave

import pytest

import voice


def _wav(seconds: float = 0.5, channels: int = 1, width: int = 2, rate: int = 16000) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as recording:
        recording.setnchannels(channels)
        recording.setsampwidth(width)
        recording.setframerate(rate)
        recording.writeframes(b"\x00" * int(rate * seconds) * width * channels)
    return buffer.getvalue()


def test_pcm_from_a_16_khz_mono_recording():
    pcm, rate = voice.pcm_from_wav(_wav(0.5))
    assert rate == 16000 and len(pcm) == 16000


@pytest.mark.parametrize("wav, message", [
    (_wav(channels=2), "Mono"),
    (b"not a wav", "nicht gelesen"),
    (_wav(seconds=voice.MAX_SECONDS + 1), "länger als"),
], ids=["stereo", "not-a-wav", "too-long"])  # bytes as IDs overflow PYTEST_CURRENT_TEST on Windows
def test_unusable_recordings_are_refused_with_a_readable_message(wav, message):
    with pytest.raises(voice.VoiceError, match=message):
        voice.pcm_from_wav(wav)


def test_dictation_with_the_live_runtime_or_an_own_whisper(monkeypatch):
    monkeypatch.delenv("PYTHIA_DICTATION", raising=False)
    monkeypatch.setattr(voice, "STT_URL", "")
    assert voice.dictation_enabled(True) and not voice.dictation_enabled(False)
    monkeypatch.setattr(voice, "STT_URL", "http://127.0.0.1:2022")
    assert voice.dictation_enabled(False)  # own server, no AWS call: also in demo mode
    monkeypatch.setenv("PYTHIA_DICTATION", "0")
    assert not voice.dictation_enabled(True)


def test_transcribe_returns_the_text(monkeypatch):
    async def fake_stream(pcm, rate, language):
        assert rate == 16000 and language == "de-CH"
        return "  Wir sind ein Kabelnetzbetreiber mit 45 Mitarbeitenden. "
    monkeypatch.setattr(voice, "_transcribe_stream", fake_stream)
    assert voice.transcribe(_wav(), "de-CH") == "Wir sind ein Kabelnetzbetreiber mit 45 Mitarbeitenden."


def test_silence_and_service_errors_become_voice_errors(monkeypatch):
    async def silence(pcm, rate, language):
        return ""

    async def denied(pcm, rate, language):
        raise PermissionError("AccessDenied")

    monkeypatch.setattr(voice, "_transcribe_stream", silence)
    with pytest.raises(voice.VoiceError, match="nichts verstanden"):
        voice.transcribe(_wav())
    monkeypatch.setattr(voice, "_transcribe_stream", denied)
    with pytest.raises(voice.VoiceError, match="tippen"):
        voice.transcribe(_wav())


def test_whisper_server_gets_the_wav_as_multipart_with_a_two_letter_language(monkeypatch):
    gesendet = {}

    def urlopen(anfrage, timeout):
        gesendet.update(url=anfrage.full_url, body=anfrage.data, typ=anfrage.headers["Content-type"])
        return io.BytesIO(b'{"text": " Wir sind ein Kabelnetzbetreiber. "}')
    monkeypatch.setattr(voice, "STT_URL", "http://127.0.0.1:2022")
    monkeypatch.setattr(voice.urllib.request, "urlopen", urlopen)
    assert voice.transcribe(_wav(0.5), "de-CH") == "Wir sind ein Kabelnetzbetreiber."
    assert gesendet["url"] == "http://127.0.0.1:2022/v1/audio/transcriptions"
    assert gesendet["typ"].startswith("multipart/form-data; boundary=")
    assert b'name="language"\r\n\r\nde\r\n' in gesendet["body"] and b"RIFF" in gesendet["body"]
