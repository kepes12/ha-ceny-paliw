"""Stałe integracji Paliwa PL."""
from __future__ import annotations

DOMAIN = "paliwa_pl"

CONF_PRODUCTS = "products"
CONF_VAT = "vat"
CONF_MARGIN = "margin"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_PRODUCTS = ["pb95", "pb98", "on_ekodiesel"]
DEFAULT_VAT = 8  # % – stawka w programie CPN (zmień na 23, gdy CPN wygaśnie)
DEFAULT_MARGIN = 0.30  # zł/l – marża stacji wliczana do ceny maksymalnej w CPN
DEFAULT_SCAN_INTERVAL = 60  # minuty

API_URL = "https://tool.orlen.pl/api/wholesalefuelprices"
STORE_VERSION = 1
HISTORY_LIMIT = 30
