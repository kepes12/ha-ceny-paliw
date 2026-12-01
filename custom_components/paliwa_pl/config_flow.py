"""Konfiguracja z poziomu UI (kreator + opcje)."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import PaliwaApiError, async_fetch_prices
from .const import (
    CONF_MARGIN,
    CONF_PRODUCTS,
    CONF_SCAN_INTERVAL,
    CONF_VAT,
    DEFAULT_MARGIN,
    DEFAULT_PRODUCTS,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_VAT,
    DOMAIN,
)
from .logic import PRODUCTS


def _schema(d: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_PRODUCTS, default=d.get(CONF_PRODUCTS, DEFAULT_PRODUCTS)): SelectSelector(
                SelectSelectorConfig(
                    options=[{"value": k, "label": v["name"]} for k, v in PRODUCTS.items()],
                    multiple=True,
                    mode=SelectSelectorMode.LIST,
                )
            ),
            vol.Required(CONF_VAT, default=d.get(CONF_VAT, DEFAULT_VAT)): NumberSelector(
                NumberSelectorConfig(min=0, max=30, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="%")
            ),
            vol.Required(CONF_MARGIN, default=d.get(CONF_MARGIN, DEFAULT_MARGIN)): NumberSelector(
                NumberSelectorConfig(min=0, max=2, step=0.01, mode=NumberSelectorMode.BOX, unit_of_measurement="zł/l")
            ),
            vol.Required(
                CONF_SCAN_INTERVAL, default=d.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ): NumberSelector(
                NumberSelectorConfig(min=30, max=1440, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="min")
            ),
        }
    )


class PaliwaConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return PaliwaOptionsFlow(config_entry)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(CONF_PRODUCTS):
                errors["base"] = "no_products"
            else:
                try:
                    prices = await async_fetch_prices(async_get_clientsession(self.hass))
                except PaliwaApiError:
                    errors["base"] = "cannot_connect"
                else:
                    if not any(p in prices for p in user_input[CONF_PRODUCTS]):
                        errors["base"] = "no_data"
                    else:
                        return self.async_create_entry(title="Paliwa PL", data=user_input)

        return self.async_show_form(step_id="user", data_schema=_schema(user_input or {}), errors=errors)


class PaliwaOptionsFlow(OptionsFlow):
    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(CONF_PRODUCTS):
                errors["base"] = "no_products"
            else:
                return self.async_create_entry(title="", data=user_input)
        current = {**self._entry.data, **self._entry.options}
        return self.async_show_form(step_id="init", data_schema=_schema(user_input or current), errors=errors)
