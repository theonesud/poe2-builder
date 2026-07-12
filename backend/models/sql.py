import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from config import settings


class Base(DeclarativeBase):
    pass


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


class Character(Base):
    __tablename__ = "characters"
    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    class_name: Mapped[str] = mapped_column(String(100))
    level: Mapped[int] = mapped_column(Integer)


class BuildSnapshot(Base):
    __tablename__ = "build_snapshots"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    character_name: Mapped[str] = mapped_column(String(255))
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    passive_tree: Mapped[dict] = mapped_column(JSON)
    equipped_items: Mapped[dict] = mapped_column(JSON)
    stash_items: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    stats: Mapped[dict] = mapped_column(JSON)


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
