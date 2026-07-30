import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import AsyncGenerator, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from config import settings


class Base(DeclarativeBase):
    pass


@asynccontextmanager
async def transaction() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        async with session.begin():
            yield session


class ApiCache(Base):
    __tablename__ = "api_cache"
    url: Mapped[str] = mapped_column(String(1024), primary_key=True)
    response_body: Mapped[dict] = mapped_column(JSON)
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    ggg_account_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    ggg_access_token: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    ggg_refresh_token: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, nullable=True
    )


class BuildSnapshot(Base):
    __tablename__ = "build_snapshots"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), index=True)
    character_class: Mapped[str] = mapped_column(String(100))
    character_level: Mapped[int] = mapped_column(Integer, default=1)
    active_weapon_set: Mapped[str] = mapped_column(String(50), default="Set I")
    active_league: Mapped[str] = mapped_column(String(100), default="Standard")
    target_preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    equipped_items: Mapped[dict] = mapped_column(JSON, default=dict)
    skill_setups: Mapped[dict] = mapped_column(JSON, default=dict)
    allocated_passives: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class Chat(Base):
    __tablename__ = "chats"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), default="New Chat")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    chat_id: Mapped[Optional[uuid.UUID]] = mapped_column(nullable=True, index=True)
    role: Mapped[str] = mapped_column(String(30))
    content: Mapped[Optional[str]] = mapped_column(nullable=True)
    thinking: Mapped[Optional[str]] = mapped_column(nullable=True)
    tool_calls: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    tool_call_id: Mapped[Optional[str]] = mapped_column(nullable=True)
    name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    run_id: Mapped[Optional[uuid.UUID]] = mapped_column(nullable=True, index=True)
    run_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    run_score_detail: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    prompt_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cost: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


class SecretChat(Base):
    __tablename__ = "secret_chats"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), default="New Chat")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class SecretChatMessage(Base):
    __tablename__ = "secret_chat_messages"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    chat_id: Mapped[Optional[uuid.UUID]] = mapped_column(nullable=True, index=True)
    role: Mapped[str] = mapped_column(String(30))
    content: Mapped[Optional[str]] = mapped_column(nullable=True)
    thinking: Mapped[Optional[str]] = mapped_column(nullable=True)
    tool_calls: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    tool_call_id: Mapped[Optional[str]] = mapped_column(nullable=True)
    name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    run_id: Mapped[Optional[uuid.UUID]] = mapped_column(nullable=True, index=True)
    run_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    run_score_detail: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    prompt_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cost: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


class AgentGene(Base):
    __tablename__ = "agent_genes"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    target: Mapped[str] = mapped_column(String(100), index=True)
    content: Mapped[str] = mapped_column(nullable=False)
    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(nullable=True)
    score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    score_detail: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    generation: Mapped[int] = mapped_column(Integer, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    trace_ids: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    mutation_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class EvalQuery(Base):
    __tablename__ = "eval_queries"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    query: Mapped[str] = mapped_column(nullable=False)
    expected_behavior: Mapped[Optional[str]] = mapped_column(nullable=True)
    category: Mapped[str] = mapped_column(String(50), default="general")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
)
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)
