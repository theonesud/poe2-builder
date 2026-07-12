import os

import pytest
from httpx import AsyncClient

from config import settings


@pytest.mark.asyncio
async def test_build_flow(client: AsyncClient):
    account_name = settings.GGG_ACCOUNT_NAME or os.getenv("GGG_ACCOUNT_NAME")
    poesessid = settings.GGG_POESESSID or os.getenv("GGG_POESESSID")
    if not account_name:
        pytest.fail(
            "\n"
            "========================================================================\n"
            "MISSING GGG ACCOUNT NAME: GGG_ACCOUNT_NAME is not set!\n"
            "Please follow these steps to authenticate using session cookie bypass:\n"
            "1. Open pathofexile.com in your web browser and log in.\n"
            "2. Open Developer Tools (F12) -> Application/Storage tab -> Cookies -> pathofexile.com.\n"
            "3. Copy the value of the 'POESESSID' cookie.\n"
            "4. Copy your public Account Name (top-left of pathofexile.com menu).\n"
            "5. Open your backend/.env file and fill in the values:\n"
            "   GGG_ACCOUNT_NAME=your_poe_account_name\n"
            "   GGG_POESESSID=your_poesessid_cookie_value\n"
            "6. Rerun `./test.sh` to run the real tests.\n"
            "========================================================================"
        )

    sync_resp = await client.post(
        "/api/v1/build/sync",
        json={
            "user_id": "00000000-0000-0000-0000-000000000000",
            "account_name": account_name,
            "poesessid": poesessid,
            "league": "Standard",
        },
    )
    assert sync_resp.status_code == 200
    sync_data = sync_resp.json()
    assert sync_data["status"] == "success"
    char_name = sync_data["character"]["name"]
    assert "life" in sync_data["stats"]

    stats_resp = await client.get(
        "/api/v1/build/stats?user_id=00000000-0000-0000-0000-000000000000"
    )
    assert stats_resp.status_code == 200
    stats_data = stats_resp.json()
    assert stats_data["character_name"] == char_name
    assert "life" in stats_data["stats"]

    recommend_resp = await client.post(
        "/api/v1/build/recommend",
        json={
            "user_id": "00000000-0000-0000-0000-000000000000",
            "account_name": account_name,
            "poesessid": poesessid,
            "league": "Standard",
        },
    )
    assert recommend_resp.status_code == 200
    rec_data = recommend_resp.json()
    assert "weaknesses" in rec_data
    assert "recommendations" in rec_data


@pytest.mark.asyncio
async def test_manual_build_flow(client: AsyncClient):
    # Test manual input path
    sync_resp = await client.post(
        "/api/v1/build/sync",
        json={
            "user_id": "11111111-1111-1111-1111-111111111111",
            "is_manual": True,
            "character_name": "TestMercenary",
            "character_class": "Mercenary",
            "character_level": 45,
            "equipped_items": [
                {
                    "baseType": "Heavy Armor",
                    "explicitMods": ["+30 to maximum Life", "+15% to Fire Resistance"],
                }
            ],
            "passives": ["+10 to maximum Life", "+5% to Fire Resistance"],
            "stash_items": [
                {
                    "baseType": "Plate Mail",
                    "explicitMods": ["+60 to maximum Life", "+25% to Fire Resistance"],
                }
            ],
        },
    )
    assert sync_resp.status_code == 200
    sync_data = sync_resp.json()
    assert sync_data["status"] == "success"
    assert sync_data["character"]["name"] == "TestMercenary"
    assert sync_data["character"]["class"] == "Mercenary"
    assert sync_data["character"]["level"] == 45
    assert "life" in sync_data["stats"]

    stats_resp = await client.get(
        "/api/v1/build/stats?user_id=11111111-1111-1111-1111-111111111111"
    )
    assert stats_resp.status_code == 200
    stats_data = stats_resp.json()
    assert stats_data["character_name"] == "TestMercenary"
    assert "life" in stats_data["stats"]

    recommend_resp = await client.post(
        "/api/v1/build/recommend",
        json={
            "user_id": "11111111-1111-1111-1111-111111111111",
            "is_manual": True,
            "league": "Standard",
        },
    )
    assert recommend_resp.status_code == 200
    rec_data = recommend_resp.json()
    assert "weaknesses" in rec_data
    assert "recommendations" in rec_data


@pytest.mark.asyncio
async def test_mercenary_level_42_build_flow(client: AsyncClient):
    sync_resp = await client.post(
        "/api/v1/build/sync",
        json={
            "user_id": "22222222-2222-2222-2222-222222222222",
            "is_manual": True,
            "character_name": "Level42Mercenary",
            "character_class": "Mercenary",
            "character_level": 42,
            "equipped_items": [
                {
                    "baseType": "Steel Crossbow",
                    "inventoryId": "Weapon",
                    "explicitMods": [
                        "Adds 100 to Physical Damage",
                        "10% increased Critical Strike Chance",
                    ],
                },
                {
                    "baseType": "Crossbow 2",
                    "inventoryId": "Offhand",
                    "explicitMods": [
                        "Adds 50 to Physical Damage",
                        "Adds 20 to Cold Damage",
                        "6% increased Critical Strike Chance",
                        "38% increased Elemental Damage",
                    ],
                },
                {
                    "baseType": "Helmet",
                    "inventoryId": "Helmet",
                    "explicitMods": ["+347 to Armour", "20% reduced Light Radius"],
                },
                {
                    "baseType": "Body Armour",
                    "inventoryId": "Chest",
                    "explicitMods": [
                        "+492 to Armour",
                        "+15% to Fire Resistance",
                        "+15% to maximum Life",
                    ],
                },
                {
                    "baseType": "Gloves",
                    "inventoryId": "Gloves",
                    "explicitMods": [
                        "+119 to Armour",
                        "+10% to Fire Resistance",
                        "+25 to Accuracy Rating",
                        "+46 to maximum Mana",
                        "12% increased Rarity of Items found",
                    ],
                },
                {
                    "baseType": "Boots",
                    "inventoryId": "Boots",
                    "explicitMods": [
                        "+58 to Armour",
                        "+50 to Evasion Rating",
                        "20% increased Movement Speed",
                        "+5 Life Regenerated per Second",
                        "95% increased Stun Threshold",
                    ],
                },
                {
                    "baseType": "Belt",
                    "inventoryId": "Belt",
                    "explicitMods": [
                        "+163 to Armour",
                        "+58 to maximum Life",
                        "+3 Life Regenerated per Second",
                    ],
                },
                {
                    "baseType": "Amulet",
                    "inventoryId": "Amulet",
                    "explicitMods": [
                        "24% increased Mana Regeneration Rate",
                        "+19 to maximum Energy Shield",
                        "+3 Life Regenerated per Second",
                    ],
                },
                {
                    "baseType": "Left Ring",
                    "inventoryId": "Ring1",
                    "explicitMods": [
                        "+17% to Chaos Resistance",
                        "+151 to Accuracy Rating",
                        "+113 to Evasion Rating",
                        "5% of Damage leeched as Life",
                        "Onslaught",
                    ],
                },
                {
                    "baseType": "Right Ring",
                    "inventoryId": "Ring2",
                    "explicitMods": [
                        "17% increased Mana Regeneration Rate",
                        "+10% to Light Radius",
                        "+28% to Cold Resistance",
                        "+5% to all Elemental Resistances",
                        "+43 to Accuracy Rating",
                        "Adds Lightning Damage to Attacks",
                    ],
                },
            ],
            "passives": [
                "+104 to maximum Life",
                "+25% to Attack Speed",
                "30% increased Physical Damage",
                "25% increased Damage",
                "25% increased elemental Damage",
            ],
            "stash_items": [],
        },
    )
    assert sync_resp.status_code == 200
    sync_data = sync_resp.json()
    assert sync_data["status"] == "success"
    assert sync_data["character"]["name"] == "Level42Mercenary"
    assert sync_data["character"]["class"] == "Mercenary"
    assert sync_data["character"]["level"] == 42

    # Verify calculated stats match or represent user's requirements
    stats = sync_data["stats"]
    assert stats["life"] > 700
    assert stats["armour"] >= 1179
    assert stats["evasion"] >= 163

    recommend_resp = await client.post(
        "/api/v1/build/recommend",
        json={
            "user_id": "22222222-2222-2222-2222-222222222222",
            "is_manual": True,
            "league": "Standard",
        },
    )
    assert recommend_resp.status_code == 200
    rec_data = recommend_resp.json()
    assert "weaknesses" in rec_data
    assert "recommendations" in rec_data

    # Print out for the user
    import json

    print("\n--- LEVEL 42 MERCENARY RECOMMENDATIONS ---")
    print(json.dumps(rec_data, indent=2))
    print("------------------------------------------")
