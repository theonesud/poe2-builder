import asyncio
import json
import os
import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

import httpx
from sqlalchemy import select, text

from config import settings
from models.sql import BuildSnapshot, transaction
from services.ai.ai import google_search
from services.metadata import metadata_service
from services.pob import PobLuaEngine

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "calculate_stats",
            "description": "Calculate character stats (life, mana, energy shield, armour, evasion, resistances, DPS, EHP) from equipped items and allocated passive tree nodes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "equipped_items": {
                        "type": "array",
                        "description": "List of equipped items, each with baseType, inventoryId (slot), explicitMods, implicitMods",
                        "items": {
                            "type": "object",
                            "properties": {
                                "baseType": {"type": "string"},
                                "inventoryId": {"type": "string"},
                                "explicitMods": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                },
                                "implicitMods": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                },
                            },
                        },
                    },
                    "passive_mods": {
                        "type": "array",
                        "description": "List of allocated passive node stat strings (e.g. '+30 to maximum Life')",
                        "items": {"type": "string"},
                    },
                },
                "required": ["equipped_items", "passive_mods"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_items",
            "description": "Search for Path of Exile 2 items, active skill gems, support gems, or modifiers by keyword. Returns matching entries from the game database.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search keyword (e.g. 'crossbow', 'fire', 'spark', 'minion')",
                    },
                    "category": {
                        "type": "string",
                        "description": "Optional category filter: 'items', 'active_gems', 'support_gems', 'modifiers', or 'all' (default)",
                        "enum": [
                            "items",
                            "active_gems",
                            "support_gems",
                            "modifiers",
                            "all",
                        ],
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_trade_market",
            "description": "Search the Path of Exile 2 trade market for gear upgrades matching specific stat requirements.",
            "parameters": {
                "type": "object",
                "properties": {
                    "stat_type": {
                        "type": "string",
                        "description": "The stat to search for: 'life', 'fire_res', 'cold_res', 'lightning_res', 'chaos_res'",
                        "enum": [
                            "life",
                            "fire_res",
                            "cold_res",
                            "lightning_res",
                            "chaos_res",
                        ],
                    },
                    "min_value": {
                        "type": "integer",
                        "description": "Minimum value of the stat to search for",
                    },
                    "league": {
                        "type": "string",
                        "description": "League to search in (default: Standard)",
                        "default": "Standard",
                    },
                },
                "required": ["stat_type", "min_value"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_skill_tree",
            "description": "Search the passive skill tree for nodes matching a keyword. Returns node names, stats, and whether they are ascendancy nodes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search keyword to find matching passive tree nodes (e.g. 'life', 'fire damage', 'minion')",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_game_metadata",
            "description": "Get available game metadata including character classes, equipment slots, base item types, active gems, support gems, and modifiers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "description": "Metadata category to retrieve: 'classes', 'slots', 'base_types', 'active_gems', 'support_gems', 'modifiers', or 'all' (default)",
                        "enum": [
                            "classes",
                            "slots",
                            "base_types",
                            "active_gems",
                            "support_gems",
                            "modifiers",
                            "all",
                        ],
                    }
                },
                "required": ["category"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_build",
            "description": "Save or update a build snapshot in the database.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Build name"},
                    "character_class": {
                        "type": "string",
                        "description": "Character class (Mercenary, Witch, Ranger, Warrior, Monk, Sorcerer)",
                    },
                    "character_level": {
                        "type": "integer",
                        "description": "Character level (1-100)",
                    },
                    "active_weapon_set": {
                        "type": "string",
                        "description": "Active weapon set: 'Set I' or 'Set II'",
                    },
                    "active_league": {
                        "type": "string",
                        "description": "League: 'Standard' or 'Hardcore'",
                    },
                    "equipped_items": {
                        "type": "array",
                        "description": "List of equipped items",
                        "items": {"type": "object"},
                    },
                    "skill_setups": {
                        "type": "array",
                        "description": "List of skill setups with gem name, level, quality, supportGems",
                        "items": {"type": "object"},
                    },
                    "allocated_passives": {
                        "type": "array",
                        "description": "List of allocated passive node IDs or stat strings",
                        "items": {"type": "string"},
                    },
                    "target_preferences": {
                        "type": "object",
                        "description": "Target stat preferences (e.g. life, fire_res, cold_res)",
                    },
                },
                "required": ["name", "character_class", "character_level"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "load_build",
            "description": "Load a previously saved build snapshot by its ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "build_id": {
                        "type": "string",
                        "description": "UUID of the build to load",
                    }
                },
                "required": ["build_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_builds",
            "description": "List all saved builds with their name, class, level, and last updated time.",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "google_search",
            "description": "Search the web for up-to-date information, news, build guides, or general knowledge about Path of Exile 2.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search query term or phrase.",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "execute_sql_query",
            "description": "Execute a read-only SQL SELECT query on the database to analyze build data, answer questions, or perform custom calculations.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The SELECT query to execute on the database.",
                    }
                },
                "required": ["query"],
            },
        },
    },
]


async def calculate_stats(
    equipped_items: list,
    passive_mods: list,
) -> dict:
    engine = PobLuaEngine()
    return engine.calculate(equipped_items, passive_mods)


async def search_items(query: str, category: str = "all") -> list:
    options = await metadata_service.get_options()
    results = []
    q = query.lower()

    if category in ("all", "active_gems"):
        for gem in options.get("active_gems", []):
            if q in gem.lower():
                results.append({"type": "active_gem", "name": gem})

    if category in ("all", "support_gems"):
        for gem in options.get("support_gems", []):
            if q in gem.lower():
                results.append({"type": "support_gem", "name": gem})

    if category in ("all", "items"):
        for slot, types in options.get("base_types", {}).items():
            for t in types:
                if q in t.lower():
                    results.append({"type": "base_item", "slot": slot, "name": t})

    if category in ("all", "modifiers"):
        for mod in options.get("modifiers", []):
            if q in mod.lower():
                results.append({"type": "modifier", "text": mod})

    return results[:50]


async def search_trade_market(
    stat_type: str,
    min_value: int,
    league: str = "Standard",
) -> list:
    stat_map = {
        "fire_res": "pseudo.pseudo_total_fire_resistance",
        "cold_res": "pseudo.pseudo_total_cold_resistance",
        "lightning_res": "pseudo.pseudo_total_lightning_resistance",
        "life": "pseudo.pseudo_total_life",
    }
    stat_id = stat_map.get(stat_type)
    if not stat_id:
        return [{"error": f"Unknown stat type: {stat_type}"}]

    payload = {
        "query": {
            "status": {"option": "online"},
            "stats": [
                {
                    "type": "and",
                    "filters": [
                        {
                            "id": stat_id,
                            "value": {"min": min_value},
                        }
                    ],
                }
            ],
        }
    }

    async with httpx.AsyncClient() as client:
        r = await client.post(
            f"https://www.pathofexile.com/api/trade2/search/{league}",
            json=payload,
            headers={
                "User-Agent": "OAuth poe2-builder/0.1.0 (contact: admin@example.com)"
            },
            timeout=5.0,
        )
        if r.status_code != 200:
            return [{"error": f"Trade API returned {r.status_code}"}]

        res = r.json()
        search_id = res.get("id")
        hashes = res.get("result", [])[:5]
        if not hashes or not search_id:
            return [{"message": "No items found matching criteria"}]

        hashes_str = ",".join(hashes)
        fetch_url = f"https://www.pathofexile.com/api/trade2/fetch/{hashes_str}?query={search_id}"
        fr = await client.get(
            fetch_url,
            headers={
                "User-Agent": "OAuth poe2-builder/0.1.0 (contact: admin@example.com)"
            },
            timeout=5.0,
        )
        if fr.status_code != 200:
            return [{"error": f"Fetch API returned {fr.status_code}"}]

        items = fr.json().get("result", [])
        return [
            {
                "name": item_info.get("item", {}).get("name", "Rare Item"),
                "baseType": item_info.get("item", {}).get("typeLine", ""),
                "price": f"{item_info.get('listing', {}).get('price', {}).get('amount', '?')} {item_info.get('listing', {}).get('price', {}).get('currency', '')}",
                "link": f"https://www.pathofexile.com/trade2/search/{league}/{search_id}",
            }
            for item_info in items
        ]


async def get_skill_tree(query: str) -> list:
    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
    tree_file = os.path.join(data_dir, "skill_tree.json")
    if not os.path.exists(tree_file):
        return [
            {"error": "Skill tree data not cached. Use refresh-cache endpoint first."}
        ]

    with open(tree_file) as f:
        tree_data = json.load(f)

    q = query.lower()
    results = []
    for node_id, node in tree_data.get("nodes", {}).items():
        name = node.get("name", "")
        stats = node.get("stats", [])
        if not name:
            continue
        if q in name.lower() or any(q in s.lower() for s in stats):
            results.append(
                {
                    "id": node_id,
                    "name": name,
                    "stats": stats,
                    "isAscendancy": bool(node.get("ascendancyName")),
                    "ascendancy": node.get("ascendancyName"),
                }
            )
    return sorted(results, key=lambda x: x["name"])[:30]


async def get_game_metadata(category: str = "all") -> dict:
    options = await metadata_service.get_options()
    if category == "all":
        return options
    if category in options:
        return {category: options[category]}
    return {"error": f"Unknown category: {category}"}


async def save_build(
    name: str,
    character_class: str,
    character_level: int,
    active_weapon_set: str = "Set I",
    active_league: str = "Standard",
    equipped_items: list = None,
    skill_setups: list = None,
    allocated_passives: list = None,
    target_preferences: dict = None,
) -> dict:
    build_id = str(uuid.uuid4())
    snapshot = BuildSnapshot(
        id=uuid.UUID(build_id),
        name=name,
        character_class=character_class,
        character_level=character_level,
        active_weapon_set=active_weapon_set,
        active_league=active_league,
        target_preferences=target_preferences or {},
        equipped_items={"items": equipped_items or []},
        skill_setups={"setups": skill_setups or []},
        allocated_passives={"passives": allocated_passives or []},
    )
    async with transaction() as session:
        session.add(snapshot)
    return {"id": build_id, "name": name, "status": "saved"}


async def load_build(build_id: str) -> dict:
    async with transaction() as session:
        stmt = select(BuildSnapshot).where(BuildSnapshot.id == uuid.UUID(build_id))
        result = await session.execute(stmt)
        s = result.scalar_one_or_none()
        if not s:
            return {"error": "Build not found"}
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


async def list_builds() -> list:
    async with transaction() as session:
        stmt = select(BuildSnapshot).order_by(BuildSnapshot.updated_at.desc())
        result = await session.execute(stmt)
        return [
            {
                "id": str(s.id),
                "name": s.name,
                "class": s.character_class,
                "level": s.character_level,
                "updated_at": s.updated_at.isoformat() if s.updated_at else "",
            }
            for s in result.scalars().all()
        ]


def serialize(v):
    return (
        v.isoformat()
        if isinstance(v, (date, datetime))
        else float(v)
        if isinstance(v, Decimal)
        else v
    )


UNSAFE_KEYWORDS = {
    "insert",
    "update",
    "delete",
    "drop",
    "alter",
    "create",
    "truncate",
    "grant",
    "revoke",
    "replace",
    "vacuum",
    "analyze",
}
FORBIDDEN_TABLES = {
    "users",
    "chats",
    "chat_messages",
    "secret_chats",
    "secret_chat_messages",
    "agent_genes",
    "eval_queries",
}


async def execute_sql_query(query: str) -> Any:
    words = set(re.findall(r"[a-zA-Z_]+", query.lower()))
    if UNSAFE_KEYWORDS.intersection(words):
        return "Error: Write or modification queries are not allowed."
    if FORBIDDEN_TABLES.intersection(words):
        return "Error: Access to system tables is forbidden."

    async with transaction() as session:
        await session.execute(text("SET TRANSACTION READ ONLY"))
        try:
            result = await asyncio.wait_for(session.execute(text(query)), timeout=10.0)
        except asyncio.TimeoutError:
            return "Error: Query execution timed out (limit: 10 seconds)."
        if result.returns_rows:
            return [
                {k: serialize(v) for k, v in row._mapping.items()}
                for row in result.all()
            ]
        return []


SECRET_TOOLS = []


TOOL_MAP = {
    "calculate_stats": calculate_stats,
    "search_items": search_items,
    "search_trade_market": search_trade_market,
    "get_skill_tree": get_skill_tree,
    "get_game_metadata": get_game_metadata,
    "save_build": save_build,
    "load_build": load_build,
    "list_builds": list_builds,
    "google_search": google_search,
    "execute_sql_query": execute_sql_query,
}
