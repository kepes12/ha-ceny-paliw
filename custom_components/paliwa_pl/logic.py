"""Logika niezależna od Home Assistanta (parsowanie, historia, szacunki cen)."""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

# patterns – fragmenty znormalizowanej nazwy produktu z API ORLEN
# retail – czy liczymy szacunkową cenę na stacji (CPN dotyczy benzyn i ON)
PRODUCTS: dict[str, dict[str, Any]] = {
    "pb95": {"name": "Pb95", "patterns": ("pb95", "eurosuper95"), "retail": True},
    "pb98": {"name": "Pb98", "patterns": ("pb98", "superplus98"), "retail": True},
    "on_ekodiesel": {"name": "ON Ekodiesel", "patterns": ("ekodiesel",), "retail": True},
    "on_arktyczny": {"name": "ON Arktyczny 2", "patterns": ("arktyczny",), "retail": True},
    "on_ekoterm": {"name": "Olej opałowy Ekoterm", "patterns": ("ekoterm",), "retail": False},
}

_TRANS = str.maketrans(
    {"ł": "l", "ó": "o", "ą": "a", "ę": "e", "ś": "s", "ć": "c", "ń": "n", "ź": "z", "ż": "z"}
)
_NAME_KEYS = ("productName", "productSymbol", "symbol", "name", "product", "fuelName", "productCode")
_VALUE_KEYS = ("value", "price", "cena")
_DATE_KEYS = ("effectiveDate", "publishFrom", "date")


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower().translate(_TRANS))


def _first(item: dict, keys: tuple[str, ...]) -> Any:
    for k in keys:
        if item.get(k) not in (None, ""):
            return item[k]
    return None


def extract_items(payload: Any) -> list[Any]:
    """Zwraca listę rekordów niezależnie od tego, czy API zwraca listę czy obiekt."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for k in ("data", "items", "prices", "results", "result"):
            if isinstance(payload.get(k), list):
                return payload[k]
        for v in payload.values():
            if isinstance(v, list):
                return v
    return []


def match_product(item: dict) -> str | None:
    text = " ".join(_norm(str(item[k])) for k in _NAME_KEYS if item.get(k))
    for key, meta in PRODUCTS.items():
        if any(p in text for p in meta["patterns"]):
            return key
    return None


def parse_number(value: Any) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = re.sub(r"[\s\u00a0]", "", value).replace(",", ".")
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def parse_date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        m = re.search(r"\d{4}-\d{2}-\d{2}", value)
        return date.fromisoformat(m.group(0)) if m else None


def parse_prices(payload: Any) -> dict[str, dict[str, Any]]:
    """Zwraca {klucz_produktu: {"net": zł/l netto, "date": date|None}}."""
    candidates: dict[str, list[tuple]] = {}
    for item in extract_items(payload):
        if not isinstance(item, dict):
            continue
        key = match_product(item)
        if key is None:
            continue
        raw = parse_number(_first(item, _VALUE_KEYS))
        if raw is None or raw <= 0:
            continue
        net = raw / 1000 if raw > 100 else raw  # API: zł/m³ → zł/l
        eff = parse_date(_first(item, _DATE_KEYS))
        no_location = not (item.get("locationName") or item.get("locationSymbol"))
        candidates.setdefault(key, []).append((no_location, eff or date.min, net, eff))
    out: dict[str, dict[str, Any]] = {}
    for key, lst in candidates.items():
        best = max(lst, key=lambda t: (t[0], t[1]))
        out[key] = {"net": round(best[2], 4), "date": best[3]}
    return out


def update_history(
    history: list[dict], eff_date: date | None, net: float, today: date, limit: int = 30
) -> list[dict]:
    """Utrzymuje po jednym wpisie na datę obowiązywania cennika."""
    d = (eff_date or today).isoformat()
    hist = [dict(h) for h in history if isinstance(h, dict) and "date" in h and "net" in h]
    hist.sort(key=lambda h: h["date"])
    if hist and hist[-1]["date"] == d:
        hist[-1]["net"] = net
    elif hist and hist[-1]["date"] > d:
        pass  # starszy cennik niż już znany – ignorujemy
    else:
        hist.append({"date": d, "net": net})
    return hist[-limit:]


def retail_price(net: float, vat: float, margin: float) -> float:
    """Wzór CPN: (hurt netto z akcyzą i opłatą paliwową + marża) × (1 + VAT)."""
    return round((net + margin) * (1 + vat / 100), 2)


def compute_estimates(
    history: list[dict], today: date, vat: float, margin: float, retail: bool
) -> dict[str, Any] | None:
    if not history:
        return None
    cur = history[-1]
    prev = history[-2] if len(history) > 1 else None
    net = cur["net"]
    eff = date.fromisoformat(cur["date"])
    out: dict[str, Any] = {
        "net": net,
        "effective_date": cur["date"],
        "prev_net": prev["net"] if prev else None,
        "wholesale_change_gr": round((net - prev["net"]) * 100, 2) if prev else None,
    }
    if retail:
        # Cena maksymalna na dzień D wynika z hurtu z D-1; na D+1 – z dzisiejszego hurtu.
        changed_today = eff >= today
        base_today = prev["net"] if (changed_today and prev) else net
        out["today"] = retail_price(base_today, vat, margin)
        out["tomorrow"] = retail_price(net, vat, margin)
        delta = round((out["tomorrow"] - out["today"]) * 100)
    else:
        delta = out["wholesale_change_gr"]
    out["delta_gr"] = delta
    if delta is None:
        out["trend"] = None
    else:
        out["trend"] = "up" if delta > 0.05 else "down" if delta < -0.05 else "flat"
    return out
