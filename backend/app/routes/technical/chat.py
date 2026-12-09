import json
import queue
import threading
import time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from app.technical.services.chat_service import chat_service
from app.agents.assistant import chat as assistant
from app.auth import CurrentUser, current_user
from app.config import config
from app.infrastructure.database.client import get_db

router = APIRouter(prefix="/chat", tags=["chat"])

_TURNS = 12             # messages of the conversation sent to the model
_KEPT = 1500            # a long scan result only needs its opening to be remembered


class CreateSessionRequest(BaseModel):
    title: str | None = None


class SendMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    # Daylight phase 12: the stocks picked with @ (or the one in focus) and the scan universe picked in the composer
    stocks: list[str] = Field(default_factory=list, max_length=4)
    universe: str | None = None


# An answer's structured side (blocks, steps, actions) is kept with its text: chat_messages has no column for it, and a
# new column needs a production migration (to do with the user's approval). The trailer never reaches the model or the page.
_META = "\n\n<!--daylight:"


def _pack(text: str, meta: dict) -> str:
    return text + _META + json.dumps(meta, default=str, ensure_ascii=False) + "-->"


def _unpack(content: str) -> tuple[str, dict]:
    at = content.find(_META)
    if at < 0 or not content.endswith("-->"):
        return content, {}
    try:
        return content[:at], json.loads(content[at + len(_META):-3])
    except ValueError:
        return content[:at], {}


def _shown(m: dict) -> dict:
    text, meta = _unpack(m.get("content") or "")
    return {**m, "content": text, **{k: meta.get(k) for k in ("blocks", "steps", "actions", "ms") if meta.get(k) is not None}}


_UNIVERSES = {"all_stocks": "all stocks", "nifty_total_market": "the Nifty Total Market", "nifty_500": "the Nifty 500", "nifty_50": "the Nifty 50"}


def _context(body: SendMessageRequest) -> str:
    """What the composer adds for the model: the stocks picked with @ (checked against the app's list) and the universe."""
    from app.glance import resolve
    notes = []
    db = get_db()
    try:
        picked = [s for s in (resolve(db, x) for x in body.stocks[:4]) if s is not None]
    finally:
        db.close()
    if picked:
        notes.append("the user means " + ", ".join(f"{s.symbol} ({s.company_name})" for s in picked))
    if body.universe in _UNIVERSES and body.universe != "all_stocks":
        notes.append(f"scan {_UNIVERSES[body.universe]} unless they name another index")
    return f"\n\n[From the page: {'; '.join(notes)}.]" if notes else ""


# ─── Sessions ─────────────────────────────────────────────────────────────────

@router.post("/sessions", status_code=201)
def create_session(body: CreateSessionRequest, user: CurrentUser = Depends(current_user)):
    return chat_service.create_session(user, title=body.title)


@router.get("/sessions")
def list_sessions(limit: int = 20, user: CurrentUser = Depends(current_user)):
    return {"sessions": chat_service.list_sessions(user, limit=limit)}


@router.get("/sessions/{session_id}")
def get_session(session_id: str, user: CurrentUser = Depends(current_user)):
    session = chat_service.get_session(session_id, user)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: str, user: CurrentUser = Depends(current_user)):
    deleted = chat_service.delete_session(session_id, user)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found")


# ─── Messages ─────────────────────────────────────────────────────────────────

@router.get("/sessions/{session_id}/messages")
def get_messages(session_id: str, user: CurrentUser = Depends(current_user)):
    session = chat_service.get_session(session_id, user)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"messages": [_shown(m) for m in chat_service.get_messages(session_id)]}


def _start(session_id: str, body: SendMessageRequest, user: CurrentUser) -> list[dict]:
    """Checks, stores the user's message, and returns the conversation for the model."""
    session = chat_service.get_session(session_id, user)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if not (config.llm_api_key or (config.llm_primary == "claude" and config.anthropic_api_key)):
        raise HTTPException(status_code=503, detail="The assistant needs the Groq key in LLM_API_KEY (or Claude mode with ANTHROPIC_API_KEY)")
    chat_service.add_message(session_id, role="user", content=body.message)
    history = chat_service.get_messages(session_id, limit=20)
    conversation = [{"role": m["role"], "content": _unpack(m["content"])[0][:_KEPT]} for m in history if m["role"] in ("user", "assistant")][-_TURNS:]
    extra = _context(body)
    if extra and conversation and conversation[-1]["role"] == "user":
        conversation[-1] = {**conversation[-1], "content": conversation[-1]["content"] + extra}
    return conversation


def _save(session_id: str, answer: dict, ms: int) -> dict:
    meta = {"blocks": answer.get("blocks") or [], "steps": answer.get("steps") or [], "actions": answer.get("actions") or [], "ms": ms}
    chat_service.add_message(session_id, role="assistant", content=_pack(answer["reply"], meta), intent_type="GENERAL")
    return {"role": "assistant", "content": answer["reply"], "session_id": session_id, **meta}


@router.post("/sessions/{session_id}/messages")
def send_message(session_id: str, body: SendMessageRequest, user: CurrentUser = Depends(current_user)):
    conversation = _start(session_id, body, user)
    started = time.monotonic()
    db = get_db()
    try:
        answer = assistant.reply(db, conversation, user_id=user.id)
    except assistant.Busy:
        raise HTTPException(status_code=429, detail="The AI is over its rate limit. Try again in a minute") from None
    finally:
        db.close()
    return _save(session_id, answer, round((time.monotonic() - started) * 1000))


@router.post("/sessions/{session_id}/messages/stream")
def stream_message(session_id: str, body: SendMessageRequest, user: CurrentUser = Depends(current_user)):
    """The same answer as send_message, as server-sent events: each tool step as it starts and ends, then the message
    ({"type": "done", "message": ...}) or {"type": "error", "detail": ...}. The answer is saved even if the page stops reading."""
    conversation = _start(session_id, body, user)
    events: queue.Queue = queue.Queue()

    def work() -> None:
        started = time.monotonic()
        db = get_db()
        try:
            answer = assistant.reply(db, conversation, user_id=user.id, emit=events.put)
            events.put({"type": "done", "message": _save(session_id, answer, round((time.monotonic() - started) * 1000))})
        except assistant.Busy:
            events.put({"type": "error", "detail": "The AI is over its rate limit. Try again in a minute"})
        except Exception as e:                                   # the page must hear that it failed
            events.put({"type": "error", "detail": f"The assistant failed: {type(e).__name__}"})
        finally:
            db.close()
            events.put(None)

    threading.Thread(target=work, daemon=True).start()

    def lines():
        while True:
            e = events.get()
            if e is None:
                return
            yield "data: " + json.dumps(e, default=str, ensure_ascii=False) + "\n\n"

    return StreamingResponse(lines(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
