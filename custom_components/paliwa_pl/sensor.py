"""Sensory: hurt netto, cena na stacji dziś (szac.), prognoza na jutro, zmiana."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import CONF_MARGIN, CONF_PRODUCTS, CONF_VAT, DEFAULT_MARGIN, DEFAULT_PRODUCTS, DEFAULT_VAT, DOMAIN
from .coordinator import PaliwaCoordinator
from .logic import PRODUCTS, compute_estimates

# kind: (etykieta, ikona, jednostka, tylko_dla_retail)
KINDS: dict[str, tuple[str, str, str, bool]] = {
    "hurt_netto": ("hurt netto", "mdi:cash-minus", "zł/l", False),
    "cena_dzis": ("cena dziś", "mdi:gas-station", "zł/l", True),
    "cena_jutro": ("cena jutro", "mdi:gas-station-outline", "zł/l", True),
    "zmiana": ("zmiana jutro", "mdi:trending-up", "gr/l", False),
}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: PaliwaCoordinator = hass.data[DOMAIN][entry.entry_id]
    conf = {**entry.data, **entry.options}
    entities: list[PaliwaSensor] = []
    for key in conf.get(CONF_PRODUCTS, DEFAULT_PRODUCTS):
        if key not in PRODUCTS:
            continue
        for kind, (_, _, _, retail_only) in KINDS.items():
            if retail_only and not PRODUCTS[key]["retail"]:
                continue
            entities.append(PaliwaSensor(coordinator, entry, conf, key, kind))
    async_add_entities(entities)


class PaliwaSensor(CoordinatorEntity[PaliwaCoordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: PaliwaCoordinator, entry: ConfigEntry, conf: dict, key: str, kind: str) -> None:
        super().__init__(coordinator)
        self._key = key
        self._kind = kind
        self._vat = float(conf.get(CONF_VAT, DEFAULT_VAT))
        self._margin = float(conf.get(CONF_MARGIN, DEFAULT_MARGIN))
        label, icon, unit, _ = KINDS[kind]
        self._attr_name = f"{PRODUCTS[key]['name']} {label}"
        self._attr_icon = icon
        self._attr_native_unit_of_measurement = unit
        self._attr_unique_id = f"{entry.entry_id}_{key}_{kind}"
        self.entity_id = f"sensor.paliwa_{key}_{kind}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Paliwa PL",
            manufacturer="ORLEN (dane hurtowe) + wzór CPN",
            model="Ceny i prognoza",
            entry_type=DeviceEntryType.SERVICE,
        )

    def _calc(self) -> dict[str, Any] | None:
        item = (self.coordinator.data or {}).get(self._key)
        if not item:
            return None
        return compute_estimates(
            item["history"], dt_util.now().date(), self._vat, self._margin, PRODUCTS[self._key]["retail"]
        )

    @property
    def available(self) -> bool:
        return super().available and self._calc() is not None

    @property
    def native_value(self) -> float | None:
        c = self._calc()
        if c is None:
            return None
        if self._kind == "hurt_netto":
            return round(c["net"], 3)
        if self._kind == "cena_dzis":
            return c.get("today")
        if self._kind == "cena_jutro":
            return c.get("tomorrow")
        if self._kind == "zmiana":
            return c.get("delta_gr")
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        c = self._calc()
        if c is None:
            return None
        attrs: dict[str, Any] = {
            "obowiazuje_od": c["effective_date"],
            "hurt_netto_zl_l": c["net"],
            "hurt_poprzedni_zl_l": c["prev_net"],
            "trend": c["trend"],
            "vat_proc": self._vat,
            "marza_zl_l": self._margin,
        }
        if self._kind in ("cena_jutro", "zmiana"):
            item = (self.coordinator.data or {}).get(self._key, {})
            attrs["historia_hurtu"] = item.get("history", [])[-14:]
        if self._kind == "cena_jutro":
            attrs["wzor"] = "(hurt netto + marża) × (1 + VAT)"
        return attrs
