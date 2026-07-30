import asyncio
import json
import time
import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select

from agent.agent import PROMPT, run_agent
from agent.evolution import EvolutionEngine
from agent.tools import TOOLS
from config import logger, settings
from models.sql import (
    Chat,
    ChatMessage,
    SecretChat,
    SecretChatMessage,
    transaction,
)

router = APIRouter(prefix="/agent", tags=["Agent"])


def parse_uuid(raw: str, name: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid {name}: {raw}")


def get_chat_models(is_secret: bool):
    if is_secret:
        if settings.ENV == "prod":
            raise HTTPException(status_code=404, detail="Not Found")
        return SecretChat, SecretChatMessage
    return Chat, ChatMessage


class AgentChatRequest(BaseModel):
    chat_id: str
    message: str
    is_secret: bool = False


@router.get("/chats")
async def list_chats(is_secret: bool = False):
    chat_cls, _ = get_chat_models(is_secret)
    async with transaction() as session:
        result = await session.execute(
            select(chat_cls).order_by(chat_cls.created_at.desc())
        )
        chats = result.scalars().all()
    return [
        {"id": str(c.id), "title": c.title, "created_at": c.created_at.isoformat()}
        for c in chats
    ]


@router.post("/chats")
async def create_chat(is_secret: bool = False):
    chat_cls, _ = get_chat_models(is_secret)
    now = datetime.utcnow()
    chat = chat_cls()
    chat.id = uuid.uuid4()
    chat.title = "New Chat"
    chat.created_at = now
    chat.updated_at = now

    async with transaction() as session:
        session.add(chat)
    return {
        "id": str(chat.id),
        "title": chat.title,
        "created_at": chat.created_at.isoformat(),
    }


@router.get("/chats/{chat_id}")
async def get_chat(chat_id: str, is_secret: bool = False):
    chat_cls, message_cls = get_chat_models(is_secret)
    async with transaction() as session:
        chat = await session.get(chat_cls, uuid.UUID(chat_id))
        if not chat:
            raise HTTPException(status_code=404, detail="Chat not found")
        result = await session.execute(
            select(message_cls)
            .where(message_cls.chat_id == uuid.UUID(chat_id))
            .order_by(message_cls.created_at)
        )
        messages = result.scalars().all()

    filtered_messages = [
        m
        for m in messages
        if settings.SHOW_THINKING_DETAILS
        or (
            m.role != "tool"
            and (m.role != "assistant" or (m.content and not m.tool_calls))
        )
    ]

    return {
        "id": str(chat.id),
        "title": chat.title,
        "created_at": chat.created_at.isoformat(),
        "messages": [
            {
                "id": str(m.id),
                "role": m.role,
                "content": m.content,
                "thinking": m.thinking if settings.SHOW_THINKING_DETAILS else None,
                "tool_calls": m.tool_calls if settings.SHOW_THINKING_DETAILS else None,
                "tool_call_id": m.tool_call_id,
                "name": m.name,
                "duration": (m.latency_ms / 1000.0)
                if m.latency_ms is not None
                else None,
                "created_at": m.created_at.isoformat(),
            }
            for m in filtered_messages
        ],
    }


@router.delete("/chats/{chat_id}")
async def delete_chat(chat_id: str, is_secret: bool = False):
    chat_uuid = parse_uuid(chat_id, "chat_id")
    chat_cls, _ = get_chat_models(is_secret)
    async with transaction() as session:
        chat = await session.get(chat_cls, chat_uuid)
        if not chat:
            raise HTTPException(status_code=404, detail="Chat not found")
        await session.delete(chat)
    return {"ok": True}


@router.delete("/chats/{chat_id}/messages/{message_id}")
async def delete_chat_message(
    chat_id: str,
    message_id: str,
    is_secret: bool = False,
):
    chat_uuid = parse_uuid(chat_id, "chat_id")
    msg_uuid = parse_uuid(message_id, "message_id")
    chat_cls, message_cls = get_chat_models(is_secret)
    async with transaction() as session:
        chat = await session.get(chat_cls, chat_uuid)
        if not chat:
            raise HTTPException(status_code=404, detail="Chat not found")
        msg = await session.get(message_cls, msg_uuid)
        if not msg or msg.chat_id != chat_uuid:
            raise HTTPException(status_code=404, detail="Message not found")
        stmt = select(message_cls).where(
            message_cls.chat_id == chat_uuid,
            message_cls.created_at >= msg.created_at,
        )
        result = await session.execute(stmt)
        for m in result.scalars().all():
            await session.delete(m)
    return {"ok": True}


@router.post("/chat")
async def chat(
    http_request: Request,
    request: AgentChatRequest,
):
    cancel_event = asyncio.Event()

    async def check_disconnect():
        while not cancel_event.is_set():
            if await http_request.is_disconnected():
                cancel_event.set()
                break
            await asyncio.sleep(0.05)

    async def generate():
        disconnect_task = asyncio.create_task(check_disconnect())

        t_start = time.time()
        try:
            async for chunk_type, text in run_agent(
                chat_id=uuid.UUID(request.chat_id),
                message=request.message,
                cancel_event=cancel_event,
                is_secret=request.is_secret,
                user_id=None,
            ):
                if cancel_event.is_set():
                    break

                key_map = {
                    "reasoning": "reasoning_content",
                    "tool_call": "tool_call",
                    "tool_response": "tool_response",
                    "title": "title",
                    "duration": "thinking_duration",
                    "user_message_id": "user_message_id",
                    "assistant_message_id": "assistant_message_id",
                }
                key = key_map.get(chunk_type, "content")
                if (
                    key in ("reasoning_content", "tool_call", "tool_response")
                    and not settings.SHOW_THINKING_DETAILS
                ):
                    continue

                val = text
                if key in ("tool_call", "tool_response"):
                    val = json.loads(text)
                elif key == "thinking_duration":
                    val = float(text)

                yield f"data: {json.dumps({'choices': [{'delta': {key: val}}]})}\n\n"
        except Exception as e:
            cancel_event.set()
            if isinstance(e, ValueError) and str(e) == "Chat not found":
                disconnect_task.cancel()
                yield f"data: {json.dumps({'error': 'Chat not found'})}\n\n"
            else:
                logger.error(f"Agent error: {e}")
                yield f"data: {json.dumps({'error': 'Error while generating response. Please try again.'})}\n\n"
            return
        finally:
            cancel_event.set()
            disconnect_task.cancel()
            try:
                await disconnect_task
            except asyncio.CancelledError:
                pass

        if cancel_event.is_set():
            return

        e2e_duration = time.time() - t_start

        yield f"data: {json.dumps({'choices': [{'delta': {'e2e_duration': e2e_duration}}]})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.post("/evolution/evolve")
async def trigger_evolution(fast: bool = True):
    engine = EvolutionEngine()
    result = await engine.run_full_evolution(
        current_prompt=PROMPT,
        current_tool_desc=TOOLS[0]["function"]["description"],
        fast=fast,
    )
    return result
