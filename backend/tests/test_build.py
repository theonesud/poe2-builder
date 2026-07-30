import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_build_lifecycle(client: AsyncClient):
    # 1. Test options endpoint
    options_res = await client.get("/api/v1/build/options")
    assert options_res.status_code == 200
    options_data = options_res.json()
    assert "classes" in options_data
    assert "active_gems" in options_data
    assert "support_gems" in options_data
    assert "modifiers" in options_data

    # Verify Gem lists and Modifiers counts & contents
    assert len(options_data["active_gems"]) > 100
    assert "Arc" in options_data["active_gems"]
    assert "Spark" in options_data["active_gems"]

    assert len(options_data["support_gems"]) >= 20
    assert "Added Lightning Damage Support" in options_data["support_gems"]
    assert "Chance to Bleed Support" in options_data["support_gems"]

    assert len(options_data["modifiers"]) > 1000
    assert any("maximum Life" in m for m in options_data["modifiers"])

    # 2. Test tree endpoint
    tree_res = await client.get("/api/v1/build/tree")
    assert tree_res.status_code == 200
    tree_data = tree_res.json()
    assert "nodes" in tree_data

    # 3. Test sync endpoint
    sync_res = await client.post(
        "/api/v1/build/sync",
        json={
            "name": "Test Spark Witch",
            "character_class": "Witch",
            "character_level": 42,
            "active_weapon_set": "Set I",
            "active_league": "Standard",
            "target_preferences": {"life": 1200, "fire_res": 75},
            "equipped_items": [
                {
                    "inventoryId": "Helmet",
                    "baseType": "Iron Helmet",
                    "explicitMods": ["+30 to maximum Life"],
                    "implicitMods": [],
                }
            ],
            "skill_setups": [
                {
                    "name": "Spark",
                    "level": 10,
                    "quality": 20,
                    "supportGems": ["Added Lightning Damage Support"],
                }
            ],
            "allocated_passives": ["node-102"],
        },
    )
    assert sync_res.status_code == 200
    sync_data = sync_res.json()
    assert sync_data["status"] == "success"
    assert "stats" in sync_data
    assert "recommendations" in sync_data

    # 4. Test save endpoint
    save_res = await client.post(
        "/api/v1/build/save",
        json={
            "name": "Test Spark Witch",
            "character_class": "Witch",
            "character_level": 42,
            "active_weapon_set": "Set I",
            "active_league": "Standard",
            "target_preferences": {"life": 1200, "fire_res": 75},
            "equipped_items": [
                {
                    "inventoryId": "Helmet",
                    "baseType": "Iron Helmet",
                    "explicitMods": ["+30 to maximum Life"],
                    "implicitMods": [],
                }
            ],
            "skill_setups": [
                {
                    "name": "Spark",
                    "level": 10,
                    "quality": 20,
                    "supportGems": ["Added Lightning Damage Support"],
                }
            ],
            "allocated_passives": ["node-102"],
        },
    )
    assert save_res.status_code == 200
    save_data = save_res.json()
    assert "id" in save_data
    build_id = save_data["id"]

    # 5. Test list endpoint
    list_res = await client.get("/api/v1/build/list")
    assert list_res.status_code == 200
    list_data = list_res.json()
    assert len(list_data) >= 1
    assert any(b["id"] == build_id for b in list_data)

    # 6. Test load endpoint
    load_res = await client.get(f"/api/v1/build/load/{build_id}")
    assert load_res.status_code == 200
    load_data = load_res.json()
    assert load_data["id"] == build_id
    assert load_data["name"] == "Test Spark Witch"
    assert load_data["character_level"] == 42


@pytest.mark.asyncio
async def test_refresh_cache(client: AsyncClient):
    res = await client.post("/api/v1/build/refresh-cache")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert "options" in data
