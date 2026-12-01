"""Koordynator odświeżania danych i historii cen."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import PaliwaApiError, async_fetch_prices
from .const import DOMAIN, HISTORY_LIMIT, STORE_VERSION
from .logic import update_history

_LOGGER = logging.getLogger(__name__)


class PaliwaCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Pobiera ceny hurtowe i trzyma historię (jeden wpis na datę cennika)."""

    def __init__(self, hass: HomeAssistant, entry_id: str, products: list[str], interval_min: int) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=interval_min),
        )
        self.products = products
        self._session = async_get_clientsession(hass)
        self._store: Store = Store(hass, STORE_VERSION, f"{DOMAIN}.{entry_id}")
        self._history: dict[str, list[dict]] = {}

    async def async_load(self) -> None:
        data = await self._store.async_load()
        if isinstance(data, dict):
            self._history = data.get("history", {})

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            prices = await async_fetch_prices(self._session)
        except PaliwaApiError as err:
            raise UpdateFailed(f"Nie udało się pobrać cen z ORLEN: {err}") from err

        today = dt_util.now().date()
        result: dict[str, dict[str, Any]] = {}
        for key in self.products:
            price = prices.get(key)
            if price is None:
                _LOGGER.warning("Brak produktu %s w odpowiedzi API ORLEN", key)
                continue
            hist = update_history(
                self._history.get(key, []), price["date"], price["net"], today, HISTORY_LIMIT
            )
            self._history[key] = hist
            result[key] = {"history": hist}

        if not result:
            raise UpdateFailed("API ORLEN nie zwróciło żadnego z wybranych produktów")

        await self._store.async_save({"history": self._history})
        return result
