import json
import os
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import desc, insert, select, update

from models.sql import AsyncSessionLocal, BuildSnapshot
from services.metadata import metadata_service
from services.pob import PobLuaEngine
from services.recommender import Recommender

router = APIRouter(prefix="/build", tags=["Build"])


class BuildStatePayload(BaseModel):
    id: Optional[str] = None
    name: str
    character_class: str
    character_level: int
    active_weapon_set: str = "Set I"
    active_league: str = "Standard"
    target_preferences: Dict[str, Any] = {}
    equipped_items: List[Dict[str, Any]] = []
    skill_setups: List[Dict[str, Any]] = []
    allocated_passives: List[str] = []


@router.get("/options")
async def get_build_options():
    return await metadata_service.get_options()


@router.post("/sync")
async def sync_build(payload: BuildStatePayload):
    engine = PobLuaEngine()

    flat_passives = []
    for node_mod in payload.allocated_passives:
        flat_passives.append(node_mod)

    flat_equipped = []
    for item in payload.equipped_items:
        slot = item.get("inventoryId", "")
        if (
            slot.startswith("Flask")
            or slot == "Weapon"
            or slot == "Offhand"
            or slot in ["Helmet", "Chest", "Gloves", "Boots", "Belt", "Ring1", "Ring2"]
        ):
            flat_equipped.append(item)

    stats = engine.calculate(flat_equipped, flat_passives)

    recommender = Recommender(league=payload.active_league)
    weaknesses = recommender.analyze_weaknesses(stats, payload.target_preferences)
    crafts = recommender.recommend_crafts(flat_equipped, weaknesses)

    market_upgrades = []
    try:
        market_upgrades = await recommender.search_market_upgrades(weaknesses)
    except Exception:
        pass

    rec_skills = []
    for setup in payload.skill_setups:
        gem_name = setup.get("name", "")
        if gem_name:
            rec_skills.append(
                f"Linked Support Gems for {gem_name} are active and scaling."
            )

    return {
        "status": "success",
        "stats": stats,
        "recommendations": {
            "skills": rec_skills,
            "gear": crafts + market_upgrades,
            "tree": [f"Allocate nodes providing {w['display']}" for w in weaknesses],
        },
    }


@router.post("/save")
async def save_build(payload: BuildStatePayload):
    build_id = payload.id
    if not build_id:
        build_id = str(uuid.uuid4())

    async with AsyncSessionLocal() as session:
        async with session.begin():
            stmt = select(BuildSnapshot).where(BuildSnapshot.id == uuid.UUID(build_id))
            res = await session.execute(stmt)
            existing = res.scalar_one_or_none()

            if existing:
                await session.execute(
                    update(BuildSnapshot)
                    .where(BuildSnapshot.id == uuid.UUID(build_id))
                    .values(
                        name=payload.name,
                        character_class=payload.character_class,
                        character_level=payload.character_level,
                        active_weapon_set=payload.active_weapon_set,
                        active_league=payload.active_league,
                        target_preferences=payload.target_preferences,
                        equipped_items={"items": payload.equipped_items},
                        skill_setups={"setups": payload.skill_setups},
                        allocated_passives={"passives": payload.allocated_passives},
                    )
                )
            else:
                snapshot = BuildSnapshot(
                    id=uuid.UUID(build_id),
                    name=payload.name,
                    character_class=payload.character_class,
                    character_level=payload.character_level,
                    active_weapon_set=payload.active_weapon_set,
                    active_league=payload.active_league,
                    target_preferences=payload.target_preferences,
                    equipped_items={"items": payload.equipped_items},
                    skill_setups={"setups": payload.skill_setups},
                    allocated_passives={"passives": payload.allocated_passives},
                )
                session.add(snapshot)

    return {"status": "success", "id": build_id}


@router.get("/list")
async def list_builds():
    async with AsyncSessionLocal() as session:
        stmt = select(BuildSnapshot).order_by(desc(BuildSnapshot.updated_at))
        res = await session.execute(stmt)
        snapshots = res.scalars().all()
        return [
            {
                "id": str(s.id),
                "name": s.name,
                "class": s.character_class,
                "level": s.character_level,
                "updated_at": s.updated_at.isoformat() if s.updated_at else "",
            }
            for s in snapshots
        ]


@router.get("/load/{build_id}")
async def load_build(build_id: str):
    async with AsyncSessionLocal() as session:
        stmt = select(BuildSnapshot).where(BuildSnapshot.id == uuid.UUID(build_id))
        res = await session.execute(stmt)
        s = res.scalar_one_or_none()
        if not s:
            raise HTTPException(status_code=404, detail="Build not found")

        return {
            "id": str(s.id),
            "name": s.name,
            "character_class": s.character_class,
            "character_level": s.character_level,
            "active_weapon_set": s.active_weapon_set,
            "active_league": s.active_league,
            "target_preferences": s.target_preferences or {},
            "equipped_items": s.equipped_items.get("items", [])
            if s.equipped_items
            else [],
            "skill_setups": s.skill_setups.get("setups", []) if s.skill_setups else [],
            "allocated_passives": s.allocated_passives.get("passives", [])
            if s.allocated_passives
            else [],
        }


@router.get("/tree")
async def get_tree_data():
    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
    tree_file = os.path.join(data_dir, "skill_tree.json")
    if os.path.exists(tree_file):
        try:
            with open(tree_file, "r") as f:
                return json.load(f)
        except Exception:
            pass
    raise HTTPException(status_code=404, detail="Skill tree cache not found")


@router.post("/refresh-cache")
async def refresh_cache():
    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
    for filename in ["metadata_cache.json", "skill_tree.json"]:
        filepath = os.path.join(data_dir, filename)
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
            except Exception:
                pass
    metadata_service.cached_options = None
    options = await metadata_service.get_options()
    return {"status": "success", "options": options}
