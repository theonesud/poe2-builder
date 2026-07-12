from typing import Any, Dict, List, Optional

import httpx

from services.ggg import GGGClient


class Recommender:
    def __init__(
        self, ggg_client: Optional[GGGClient] = None, league: str = "Standard"
    ):
        self.ggg_client = ggg_client or GGGClient()
        self.league = league

    def analyze_weaknesses(self, stats: Dict[str, Any]) -> List[Dict[str, Any]]:
        weaknesses = []
        for res_name, display in [
            ("fire_res", "Fire Resistance"),
            ("cold_res", "Cold Resistance"),
            ("lightning_res", "Lightning Resistance"),
        ]:
            val = stats.get(res_name, 0)
            if val < 75:
                weaknesses.append(
                    {
                        "stat": res_name,
                        "display": display,
                        "current": val,
                        "target": 75,
                        "priority": "High",
                    }
                )
        if stats.get("life", 0) < 1500:
            weaknesses.append(
                {
                    "stat": "life",
                    "display": "Maximum Life",
                    "current": stats.get("life", 0),
                    "target": 1500,
                    "priority": "Medium",
                }
            )
        return weaknesses

    def recommend_crafts(
        self, equipped_items: List[Dict[str, Any]], weaknesses: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        crafts = []
        needed_stats = [w["display"] for w in weaknesses]
        if not needed_stats:
            needed_stats = [
                "Fire Resistance",
                "Cold Resistance",
                "Lightning Resistance",
                "maximum Life",
            ]

        for item in equipped_items:
            slot = item.get("inventoryId", "Unknown")
            mods = item.get("explicitMods", [])
            if len(mods) < 5:
                for stat in needed_stats:
                    if not any(stat in m for m in mods):
                        crafts.append(
                            {
                                "item": item.get("name", slot),
                                "slot": slot,
                                "action": f"Craft +{stat} on open modifier slot",
                                "difficulty": "Easy (bench craft)",
                            }
                        )
                        break
        return crafts

    def recommend_stash_upgrades(
        self,
        equipped_items: List[Dict[str, Any]],
        stash_items: List[Dict[str, Any]],
        weaknesses: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        upgrades = []
        for eq in equipped_items:
            slot = eq.get("inventoryId")
            if not slot:
                continue
            for st in stash_items:
                if st.get("inventoryId") == slot or st.get("baseType") == eq.get(
                    "baseType"
                ):
                    eq_life = sum(
                        1 for m in eq.get("explicitMods", []) if "maximum Life" in m
                    )
                    st_life = sum(
                        1 for m in st.get("explicitMods", []) if "maximum Life" in m
                    )
                    if st_life > eq_life:
                        upgrades.append(
                            {
                                "equipped_item": eq.get("name", slot),
                                "stash_item": st.get("name", "Stash Item"),
                                "slot": slot,
                                "reason": "Stash item has higher life modifier",
                            }
                        )
        return upgrades

    async def search_market_upgrades(
        self, weaknesses: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        upgrades = []
        if not weaknesses:
            return upgrades

        async with httpx.AsyncClient() as client:
            for w in weaknesses[:2]:
                stat_map = {
                    "fire_res": "pseudo.pseudo_total_fire_resistance",
                    "cold_res": "pseudo.pseudo_total_cold_resistance",
                    "lightning_res": "pseudo.pseudo_total_lightning_resistance",
                    "life": "pseudo.pseudo_total_life",
                }
                stat_id = stat_map.get(w["stat"])
                if not stat_id:
                    continue

                payload = {
                    "query": {
                        "status": {"option": "online"},
                        "stats": [
                            {
                                "type": "and",
                                "filters": [
                                    {
                                        "id": stat_id,
                                        "value": {"min": w["target"] - w["current"]},
                                    }
                                ],
                            }
                        ],
                    }
                }
                try:
                    r = await client.post(
                        f"https://www.pathofexile.com/api/trade2/search/{self.league}",
                        json=payload,
                        headers={
                            "User-Agent": "OAuth poe2-builder/0.1.0 (contact: admin@example.com)"
                        },
                    )
                    if r.status_code == 200:
                        res = r.json()
                        search_id = res.get("id")
                        hashes = res.get("result", [])[:3]
                        if hashes and search_id:
                            hashes_str = ",".join(hashes)
                            fetch_url = f"https://www.pathofexile.com/api/trade2/fetch/{hashes_str}?query={search_id}"
                            fr = await client.get(
                                fetch_url,
                                headers={
                                    "User-Agent": "OAuth poe2-builder/0.1.0 (contact: admin@example.com)"
                                },
                            )
                            if fr.status_code == 200:
                                items = fr.json().get("result", [])
                                for item_info in items:
                                    upgrades.append(
                                        {
                                            "stat": w["display"],
                                            "name": item_info.get("item", {}).get(
                                                "name", "Rare Upgrade"
                                            ),
                                            "price": item_info.get("listing", {}).get(
                                                "price", {}
                                            ),
                                            "link": f"https://www.pathofexile.com/trade2/search/{self.league}/{search_id}",
                                        }
                                    )
                except Exception:
                    pass
        return upgrades
