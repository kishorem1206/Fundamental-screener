"""The assistant's microphone: audio from the browser to text, through Groq's Whisper. The key stays here;
the browser only ever sends audio to this route. Nothing is stored."""
import httpx
from fastapi import APIRouter, HTTPException, UploadFile

from app.config import config

router = APIRouter(prefix="/api/voice")

_MOST_BYTES = 5_000_000     # far more than the 30 seconds the page records
_SILENCE = 0.6              # Whisper's own view that a segment held no speech
_INVENTED = {"thank you", "thanks", "thanks for watching", "thank you for watching", "you", "bye", "okay"}   # what it says for quiet audio: 2s of silence scored only 0.28 above
_HINT = "Requests about Indian stocks, such as a full analysis of HCL Tech, Reliance Industries, HDFC Bank, TCS, Infosys, Petronet LNG or Vadilal Industries."

def spoken_text(reply: dict) -> str:
    """The text Whisper heard, or nothing when it was probably silence or room noise."""
    segments = reply.get("segments") or []
    text = (reply.get("text") or "").strip()
    if segments and all((s.get("no_speech_prob") or 0) > _SILENCE for s in segments):
        return ""
    return "" if text.lower().rstrip(".,!? ") in _INVENTED else text


@router.post("/transcribe")
def transcribe(audio: UploadFile):
    if not config.llm_api_key:
        raise HTTPException(503, "Voice search needs the Groq key in LLM_API_KEY")
    body = audio.file.read(_MOST_BYTES + 1)
    if not body:
        raise HTTPException(400, "No audio was received")
    if len(body) > _MOST_BYTES:
        raise HTTPException(413, "That recording is too long")
    try:
        res = httpx.post(f"{config.llm_api_base_url}/audio/transcriptions", headers={"Authorization": f"Bearer {config.llm_api_key}"}, timeout=30,
                         files={"file": (audio.filename or "speech.webm", body, (audio.content_type or "audio/webm").split(";")[0])},
                         data={"model": config.voice_model, "temperature": "0", "response_format": "verbose_json", "language": "en", "prompt": _HINT})
    except httpx.HTTPError:
        raise HTTPException(502, "Could not reach the speech service") from None
    if res.status_code == 429:
        raise HTTPException(429, "The speech service is busy. Try again in a minute")
    if res.status_code != 200:
        raise HTTPException(502, "The speech service could not read that recording")
    return {"text": spoken_text(res.json())}
