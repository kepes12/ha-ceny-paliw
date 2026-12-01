"""Pobieranie hurtowych cen paliw ORLEN (publiczne, nieoficjalne API)."""
from __future__ import annotations

import asyncio
from typing import Any

import aiohttp

from .const import API_URL
from .logic import parse_prices

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; HomeAssistant paliwa_pl)",
    "Accept": "application/json, text/plain, */*",
}


class PaliwaApiError(Exception):
    """Błąd pobierania lub parsowania danych."""


async def async_fetch_prices(session: aiohttp.ClientSession) -> dict[str, dict[str, Any]]:
    try:
        async with asyncio.timeout(30):
            async with session.get(API_URL, headers=HEADERS) as resp:
                if resp.status != 200:
                    raise PaliwaApiError(f"HTTP {resp.status}")
                payload = await resp.json(content_type=None)
    except PaliwaApiError:
        raise
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
        # ValueError obejmuje m.in. HTML "Request Rejected" z WAF zamiast JSON
        raise PaliwaApiError(str(err)) from err
    return parse_prices(payload)
