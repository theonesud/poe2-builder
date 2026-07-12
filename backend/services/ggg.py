from datetime import datetime, timedelta
from typing import Any, Dict, Optional

import httpx
from sqlalchemy import insert, select, update

from models.sql import ApiCache, AsyncSessionLocal


class GGGClient:
    def __init__(self, account_name: str = "", poesessid: Optional[str] = None):
        if "-" in account_name and account_name.split("-")[-1].isdigit():
            account_name = "#".join(account_name.rsplit("-", 1))
        self.account_name = account_name
        self.poesessid = poesessid
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "Accept-Language": "en-US,en;q=0.9",
            "X-Requested-With": "XMLHttpRequest",
            "Referer": "https://www.pathofexile.com/account/view-profile",
        }
        self.cookies = {}
        if poesessid:
            self.cookies["POESESSID"] = poesessid

    async def _get_cached_or_fetch(
        self, url: str, params: Optional[Dict[str, Any]] = None, ttl_seconds: int = 300
    ) -> Any:
        cache_key = url
        if params:
            cache_key += "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))

        async with AsyncSessionLocal() as session:
            stmt = select(ApiCache).where(ApiCache.url == cache_key)
            result = await session.execute(stmt)
            cache_entry = result.scalar_one_or_none()
            if cache_entry and cache_entry.expires_at > datetime.utcnow():
                return cache_entry.response_body

        async with httpx.AsyncClient() as client:
            resp = await client.get(
                url, headers=self.headers, params=params, cookies=self.cookies
            )
            if resp.status_code == 429:
                raise httpx.HTTPStatusError(
                    "Rate limit exceeded", request=resp.request, response=resp
                )
            resp.raise_for_status()
            data = resp.json()

        async with AsyncSessionLocal() as session:
            async with session.begin():
                expires_at = datetime.utcnow() + timedelta(seconds=ttl_seconds)
                if cache_entry:
                    await session.execute(
                        update(ApiCache)
                        .where(ApiCache.url == cache_key)
                        .values(response_body=data, expires_at=expires_at)
                    )
                else:
                    await session.execute(
                        insert(ApiCache).values(
                            url=cache_key, response_body=data, expires_at=expires_at
                        )
                    )
        return data

    async def get_characters(self, realm: str = "poe2") -> Any:
        return await self._get_cached_or_fetch(
            "https://www.pathofexile.com/character-window/get-characters",
            params={"accountName": self.account_name, "realm": realm},
            ttl_seconds=60,
        )

    async def get_character_details(
        self, character_name: str, realm: str = "poe2"
    ) -> Any:
        return await self._get_cached_or_fetch(
            "https://www.pathofexile.com/character-window/get-items",
            params={
                "accountName": self.account_name,
                "character": character_name,
                "realm": realm,
            },
            ttl_seconds=60,
        )

    async def get_passive_skills(self, character_name: str, realm: str = "poe2") -> Any:
        return await self._get_cached_or_fetch(
            "https://www.pathofexile.com/character-window/get-passive-skills",
            params={
                "accountName": self.account_name,
                "character": character_name,
                "realm": realm,
                "req_implicits": 1,
            },
            ttl_seconds=120,
        )

    async def get_stash_tab_items(
        self, league: str, tab_index: int = 0, realm: str = "poe2"
    ) -> Any:
        return await self._get_cached_or_fetch(
            "https://www.pathofexile.com/character-window/get-stash-items",
            params={
                "accountName": self.account_name,
                "league": league,
                "tabIndex": tab_index,
                "tabs": 1,
                "realm": realm,
            },
            ttl_seconds=300,
        )
