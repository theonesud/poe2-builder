import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import desc, select

from models.sql import AsyncSessionLocal, BuildSnapshot, Character, User
from services.ggg import GGGClient
from services.metadata import metadata_service
from services.pob import PobLuaEngine
from services.recommender import Recommender

router = APIRouter(prefix="/build", tags=["Build"])


@router.get("/options")
async def get_build_options():
    options = await metadata_service.get_options()
    return options


class SyncRequest(BaseModel):
    user_id: Optional[str] = None
    account_name: Optional[str] = None
    poesessid: Optional[str] = None
    character_name: Optional[str] = None
    league: Optional[str] = "Standard"
    is_manual: Optional[bool] = False
    character_class: Optional[str] = "Witch"
    character_level: Optional[int] = 1
    equipped_items: Optional[list] = None
    passives: Optional[list] = None
    stash_items: Optional[list] = None


@router.post("/sync")
async def sync_build(req: SyncRequest):
    uid = uuid.UUID(req.user_id) if req.user_id else uuid.uuid4()

    async with AsyncSessionLocal() as session:
        stmt = select(User).where(User.id == uid)
        res = await session.execute(stmt)
        user = res.scalar_one_or_none()
        if not user:
            user = User(id=uid)
            session.add(user)
            await session.commit()

    if req.is_manual or not req.account_name:
        char_name = req.character_name or "ManualCharacter"
        char_class = req.character_class or "Witch"
        char_level = req.character_level or 1
        equipped_items = req.equipped_items or []
        passives = req.passives or []
        stash_items = req.stash_items or []
    else:
        client = GGGClient(account_name=req.account_name, poesessid=req.poesessid)
        char_data = await client.get_characters()
        char_list = (
            char_data.get("entries", []) if isinstance(char_data, dict) else char_data
        )

        if not isinstance(char_list, list):
            char_list = (
                char_data.get("characters", []) if isinstance(char_data, dict) else []
            )

        target_char = None
        if req.character_name:
            for c in char_list:
                if c.get("name") == req.character_name:
                    target_char = c
                    break
        if not target_char and char_list:
            target_char = char_list[0]

        if not target_char:
            raise HTTPException(
                status_code=404, detail="No characters found on this account"
            )

        char_name = target_char["name"]
        char_class = target_char["class"]
        char_level = target_char["level"]

        details = await client.get_character_details(char_name)
        equipped_items = details.get("items", [])

        passive_skills = await client.get_passive_skills(char_name)
        raw_hashes = passive_skills.get("hashes", [])
        passives = []
        for h in raw_hashes:
            if isinstance(h, dict):
                passives.extend(h.get("stats", []))
            elif isinstance(h, str):
                passives.append(h)

        stash_items = []
        try:
            stash_data = await client.get_stash_tab_items(req.league or "Standard", 0)
            stash_items = stash_data.get("items", [])
        except Exception:
            pass

    engine = PobLuaEngine()
    stats = engine.calculate(equipped_items, passives)

    snapshot = BuildSnapshot(
        user_id=uid,
        character_name=char_name,
        passive_tree={"passives": passives},
        equipped_items={"items": equipped_items},
        stash_items={"items": stash_items},
        stats=stats,
    )

    async with AsyncSessionLocal() as session:
        session.add(snapshot)
        await session.commit()

    return {
        "status": "success",
        "character": {"name": char_name, "class": char_class, "level": char_level},
        "stats": stats,
    }


@router.get("/stats")
async def get_stats(user_id: str = Query(...)):
    uid = uuid.UUID(user_id)
    async with AsyncSessionLocal() as session:
        stmt = (
            select(BuildSnapshot)
            .where(BuildSnapshot.user_id == uid)
            .order_by(desc(BuildSnapshot.created_at))
        )
        res = await session.execute(stmt)
        snapshot = res.scalars().first()
        if not snapshot:
            return {"status": "error", "message": "No build snapshot found"}
        return {"stats": snapshot.stats, "character_name": snapshot.character_name}


@router.post("/recommend")
async def recommend_upgrades(req: SyncRequest):
    uid = uuid.UUID(req.user_id) if req.user_id else uuid.uuid4()
    async with AsyncSessionLocal() as session:
        stmt = (
            select(BuildSnapshot)
            .where(BuildSnapshot.user_id == uid)
            .order_by(desc(BuildSnapshot.created_at))
        )
        res = await session.execute(stmt)
        snapshot = res.scalars().first()
        if not snapshot:
            return {"status": "error", "message": "No build snapshot found"}

    recommender = Recommender(league=req.league or "Standard")
    weaknesses = recommender.analyze_weaknesses(snapshot.stats)

    crafts = recommender.recommend_crafts(
        snapshot.equipped_items.get("items", []), weaknesses
    )
    stash_upgrades = recommender.recommend_stash_upgrades(
        snapshot.equipped_items.get("items", []),
        snapshot.stash_items.get("items", []),
        weaknesses,
    )
    market_upgrades = await recommender.search_market_upgrades(weaknesses)

    return {
        "weaknesses": weaknesses,
        "recommendations": {
            "craft": crafts,
            "change": stash_upgrades,
            "buy": market_upgrades,
        },
    }
