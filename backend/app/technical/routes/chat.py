from fastapi import APIRouter, Depends, HTTPException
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
    messages = chat_service.get_messages(session_id)
    return {"messages": messages}


@router.post("/sessions/{session_id}/messages")
def send_message(session_id: str, body: SendMessageRequest, user: CurrentUser = Depends(current_user)):
    session = chat_service.get_session(session_id, user)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Persist user message
    chat_service.add_message(session_id, role="user", content=body.message)

    if not (config.llm_api_key or (config.llm_primary == "claude" and config.anthropic_api_key)):
        raise HTTPException(status_code=503, detail="The assistant needs the Groq key in LLM_API_KEY (or Claude mode with ANTHROPIC_API_KEY)")

    history = chat_service.get_messages(session_id, limit=20)
    conversation = [{"role": m["role"], "content": m["content"][:_KEPT]} for m in history if m["role"] in ("user", "assistant")][-_TURNS:]

    db = get_db()
    try:
        answer = assistant.reply(db, conversation, user_id=user.id)
    except assistant.Busy:
        raise HTTPException(status_code=429, detail="The AI is over its rate limit. Try again in a minute") from None
    finally:
        db.close()

    chat_service.add_message(session_id, role="assistant", content=answer["reply"], intent_type="GENERAL")
    return {"role": "assistant", "content": answer["reply"], "actions": answer["actions"], "session_id": session_id}
