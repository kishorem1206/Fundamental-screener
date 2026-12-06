"""The assistant's microphone (app/routes/platform/voice.py). Offline: nothing here calls Groq."""
from fastapi.testclient import TestClient

from app.config import config
from app.main import app
from app.routes.platform import voice


def test_silence_gives_nothing_even_though_whisper_invents_words():
    assert voice.spoken_text({"text": " Thank you.", "segments": [{"no_speech_prob": 0.9}]}) == ""
    assert voice.spoken_text({"text": " Vadilal", "segments": [{"no_speech_prob": 0.9}, {"no_speech_prob": 0.1}]}) == "Vadilal"
    assert voice.spoken_text({"text": " Titan"}) == "Titan"
    assert voice.spoken_text({"text": " Thank you.", "segments": [{"no_speech_prob": 0.28}]}) == ""


def test_an_empty_recording_is_refused_before_it_reaches_groq(monkeypatch):
    monkeypatch.setattr(config, "llm_api_key", "test")
    res = TestClient(app).post("/api/voice/transcribe", files={"audio": ("speech.webm", b"", "audio/webm")})
    assert res.status_code == 400


def test_no_key_says_so(monkeypatch):
    monkeypatch.setattr(config, "llm_api_key", "")
    res = TestClient(app).post("/api/voice/transcribe", files={"audio": ("speech.webm", b"x", "audio/webm")})
    assert res.status_code == 503
