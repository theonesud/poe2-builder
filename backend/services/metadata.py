import re
from typing import Any, Dict, List, Optional

import httpx


class PoE2MetadataService:
    def __init__(self):
        self.headers = {
            "User-Agent": "OAuth poe2-builder/0.1.0 (contact: admin@example.com)"
        }
        self.cached_options: Optional[Dict[str, Any]] = None

    async def get_options(self) -> Dict[str, Any]:
        if self.cached_options:
            return self.cached_options

        classes = ["Mercenary", "Witch", "Ranger", "Warrior", "Monk", "Sorcerer"]
        slots = [
            "Weapon",
            "Offhand",
            "Helmet",
            "Chest",
            "Gloves",
            "Boots",
            "Belt",
            "Amulet",
            "Ring1",
            "Ring2",
        ]
        base_types = {s: [] for s in slots}
        modifiers = set()

        async with httpx.AsyncClient() as client:
            # 1. Fetch Item Base types from GGG Trade API
            try:
                r_items = await client.get(
                    "https://www.pathofexile.com/api/trade2/data/items",
                    headers=self.headers,
                )
                if r_items.status_code == 200:
                    data = r_items.json().get("result", [])
                    for cat in data:
                        cat_id = cat.get("id")
                        entries = cat.get("entries", [])
                        types = [e.get("type") for e in entries if e.get("type")]

                        if cat_id == "weapon":
                            base_types["Weapon"].extend(types)
                        elif cat_id == "armour":
                            # Distribute general armour to slots
                            for t in types:
                                t_lower = t.lower()
                                if (
                                    "helmet" in t_lower
                                    or "circlet" in t_lower
                                    or "cap" in t_lower
                                    or "hood" in t_lower
                                    or "mask" in t_lower
                                    or "sallet" in t_lower
                                    or "bascinet" in t_lower
                                ):
                                    base_types["Helmet"].append(t)
                                elif (
                                    "gloves" in t_lower
                                    or "gauntlets" in t_lower
                                    or "mitts" in t_lower
                                ):
                                    base_types["Gloves"].append(t)
                                elif (
                                    "boots" in t_lower
                                    or "shoes" in t_lower
                                    or "greaves" in t_lower
                                ):
                                    base_types["Boots"].append(t)
                                else:
                                    base_types["Chest"].append(t)
                        elif cat_id == "accessory":
                            for t in types:
                                t_lower = t.lower()
                                if "belt" in t_lower:
                                    base_types["Belt"].append(t)
                                elif "amulet" in t_lower:
                                    base_types["Amulet"].append(t)
                                elif "ring" in t_lower:
                                    base_types["Ring1"].append(t)
                                    base_types["Ring2"].append(t)
            except Exception:
                pass

            # Fallbacks if API request fails
            if not base_types["Weapon"]:
                base_types["Weapon"] = [
                    "Steel Crossbow",
                    "Wooden Bow",
                    "Short Sword",
                    "Iron Staff",
                ]
            if not base_types["Helmet"]:
                base_types["Helmet"] = ["Iron Helmet", "Leather Cap", "Circlet"]
            if not base_types["Chest"]:
                base_types["Chest"] = ["Heavy Armor", "Plate Mail", "Silk Robe"]
            if not base_types["Gloves"]:
                base_types["Gloves"] = ["Iron Gauntlets", "Rawhide Gloves"]
            if not base_types["Boots"]:
                base_types["Boots"] = ["Steel Greaves", "Goathide Boots"]
            if not base_types["Belt"]:
                base_types["Belt"] = ["Cloth Belt", "Leather Belt", "Heavy Belt"]
            if not base_types["Amulet"]:
                base_types["Amulet"] = ["Gold Amulet", "Ruby Amulet", "Jade Amulet"]
            if not base_types["Ring1"]:
                base_types["Ring1"] = [
                    "Iron Ring",
                    "Coral Ring",
                    "Gold Ring",
                    "Sapphire Ring",
                ]
                base_types["Ring2"] = [
                    "Iron Ring",
                    "Coral Ring",
                    "Gold Ring",
                    "Sapphire Ring",
                ]
            base_types["Offhand"] = ["Buckler Shield", "Kite Shield", "Crossbow 2"]

            # 2. Fetch modifier templates from GGG Trade Stats API
            try:
                r_stats = await client.get(
                    "https://www.pathofexile.com/api/trade2/data/stats",
                    headers=self.headers,
                )
                if r_stats.status_code == 200:
                    res = r_stats.json().get("result", [])
                    for group in res:
                        for entry in group.get("entries", []):
                            text = entry.get("text")
                            if text:
                                # Remove GGG placeholder symbols to make it user friendly
                                text = text.replace("#", "X")
                                modifiers.add(text)
            except Exception:
                pass

            # 3. Fetch passive modifiers from GGG Skilltree Export
            try:
                r_tree = await client.get(
                    "https://raw.githubusercontent.com/grindinggear/poe2-skilltree-export/main/data.json",
                    headers=self.headers,
                )
                if r_tree.status_code == 200:
                    tree_data = r_tree.json()
                    for node in tree_data.get("nodes", {}).values():
                        for stat in node.get("stats", []):
                            # Sanitize bracket notation like [HitDamage|Hits] -> Hits
                            clean_stat = re.sub(r"\[[^\|\]]*\|([^\]]+)\]", r"\1", stat)
                            clean_stat = re.sub(r"\[([^\]]+)\]", r"\1", clean_stat)
                            modifiers.add(clean_stat)
            except Exception:
                pass

        if not modifiers:
            modifiers = {
                "+30 to maximum Life",
                "+60 to maximum Life",
                "+104 to maximum Life",
                "+15% to Fire Resistance",
                "+25% to Fire Resistance",
                "+28% to Cold Resistance",
                "20% increased Movement Speed",
                "30% increased Physical Damage",
            }

        self.cached_options = {
            "classes": classes,
            "slots": slots,
            "base_types": base_types,
            "modifiers": sorted(modifiers),
        }
        return self.cached_options


metadata_service = PoE2MetadataService()
