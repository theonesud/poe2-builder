import json
import os
import re
from typing import Any, Dict, Optional

import httpx


class PoE2MetadataService:
    def __init__(self):
        self.headers = {
            "User-Agent": "OAuth poe2-builder/0.1.0 (contact: admin@example.com)"
        }
        self.cached_options: Optional[Dict[str, Any]] = None
        self.data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
        os.makedirs(self.data_dir, exist_ok=True)

    async def get_options(self) -> Dict[str, Any]:
        if self.cached_options:
            return self.cached_options

        cache_file = os.path.join(self.data_dir, "metadata_cache.json")
        if os.path.exists(cache_file):
            try:
                with open(cache_file, "r") as f:
                    self.cached_options = json.load(f)
                return self.cached_options
            except Exception:
                pass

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
            "Flask1",
            "Flask2",
            "Flask3",
            "Flask4",
        ]
        base_types = {s: [] for s in slots}
        active_gems = []
        support_gems = []
        modifiers = set()

        async with httpx.AsyncClient() as client:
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

                        if cat_id == "gem":
                            for e in entries:
                                gem_name = e.get("name") or e.get("type")
                                if gem_name:
                                    if "Support" in gem_name:
                                        support_gems.append(gem_name)
                                    else:
                                        active_gems.append(gem_name)
                        elif cat_id == "weapon":
                            base_types["Weapon"].extend(types)

                        elif cat_id == "armour":
                            for t in types:
                                t_lower = t.lower()
                                if any(
                                    x in t_lower
                                    for x in [
                                        "helmet",
                                        "circlet",
                                        "cap",
                                        "hood",
                                        "mask",
                                        "sallet",
                                        "bascinet",
                                    ]
                                ):
                                    base_types["Helmet"].append(t)
                                elif any(
                                    x in t_lower
                                    for x in ["gloves", "gauntlets", "mitts"]
                                ):
                                    base_types["Gloves"].append(t)
                                elif any(
                                    x in t_lower for x in ["boots", "shoes", "greaves"]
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
                        elif cat_id == "flask":
                            for t in types:
                                for fs in ["Flask1", "Flask2", "Flask3", "Flask4"]:
                                    base_types[fs].append(t)
            except Exception:
                pass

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
            for slot_name in ["Ring1", "Ring2"]:
                if not base_types[slot_name]:
                    base_types[slot_name] = [
                        "Iron Ring",
                        "Coral Ring",
                        "Gold Ring",
                        "Sapphire Ring",
                    ]
            for slot_name in ["Flask1", "Flask2", "Flask3", "Flask4"]:
                if not base_types[slot_name]:
                    base_types[slot_name] = ["Life Flask", "Mana Flask", "Silver Flask"]
            base_types["Offhand"] = ["Buckler Shield", "Kite Shield", "Crossbow 2"]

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
                                text = text.replace("#", "X")
                                modifiers.add(text)
            except Exception:
                pass

            try:
                r_tree = await client.get(
                    "https://raw.githubusercontent.com/grindinggear/poe2-skilltree-export/main/data.json",
                    headers=self.headers,
                )
                if r_tree.status_code == 200:
                    tree_data = r_tree.json()
                    tree_file = os.path.join(self.data_dir, "skill_tree.json")
                    with open(tree_file, "w") as f:
                        json.dump(tree_data, f)
                    for node in tree_data.get("nodes", {}).values():
                        for stat in node.get("stats", []):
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

        if not active_gems:
            active_gems = [
                "Spark",
                "Frostbolt",
                "Cleave",
                "Slam",
                "Ice Shot",
                "Fireball",
                "Lightning Arrow",
                "Raise Zombie",
                "Summon Skeletons",
                "Arc",
                "Cyclone",
                "Righteous Fire",
                "Sunder",
                "Glacial Hammer",
                "Double Strike",
                "Blade Vortex",
            ]
        if not support_gems or len(support_gems) < 10:
            support_gems = [
                "Added Lightning Damage Support",
                "Added Cold Damage Support",
                "Added Fire Damage Support",
                "Elemental Focus Support",
                "Faster Attacks Support",
                "Controlled Destruction Support",
                "Minion Damage Support",
                "Concentrated Effect Support",
                "Pierce Support",
                "Fork Support",
                "Greater Multiple Projectiles Support",
                "Increased Critical Strikes Support",
                "Spell Echo Support",
                "Multistrike Support",
                "Melee Physical Damage Support",
                "Increased Armour Break Support",
                "Barbs Support",
                "Behead Support",
                "Chance to Bleed Support",
                "Acceleration Support",
                "Cirel's Cultivation",
                "Splinter Totem",
                "Echoing Cry",
                "Exposing Cry",
                "Fan The Flames",
                "Mark for Death",
            ]

        self.cached_options = {
            "classes": classes,
            "slots": slots,
            "base_types": base_types,
            "modifiers": sorted(modifiers),
            "active_gems": sorted(set(active_gems)),
            "support_gems": sorted(set(support_gems)),
        }

        try:
            with open(cache_file, "w") as f:
                json.dump(self.cached_options, f)
        except Exception:
            pass

        return self.cached_options


metadata_service = PoE2MetadataService()
