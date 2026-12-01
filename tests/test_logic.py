import importlib.util, sys, pathlib
from datetime import date

p = pathlib.Path(__file__).parent.parent / "custom_components/paliwa_pl/logic.py"
spec = importlib.util.spec_from_file_location("logic", p); L = importlib.util.module_from_spec(spec); spec.loader.exec_module(L)

def test_formula_matches_published_cpn_max_prices():
    # 21.04.2026: hurt Pb95 5212, ON 5953 zł/m3 -> max 22.04: Pb95 5,95, ON 6,75 (VAT 8%, marża 0,30)
    assert L.retail_price(5.212, 8, 0.30) == 5.95
    assert L.retail_price(5.953, 8, 0.30) == 6.75

def test_parse_variants():
    payload = [
        {"productName": "Pb95", "value": 5110, "effectiveDate": "2026-11-28T00:00:00", "locationName": None},
        {"productName": "ONEkodiesel", "value": "6 408,00", "effectiveDate": "2026-11-28"},
        {"productName": "Benzyna bezołowiowa - Super Plus 98", "value": 5696.0, "effectiveDate": "2026-11-28"},
        {"productName": "ONEkoterm", "value": 5151, "effectiveDate": "2026-11-28"},
        {"productName": "Nieznany", "value": 1},
    ]
    r = L.parse_prices({"data": payload})
    assert r["pb95"]["net"] == 5.11 and r["pb95"]["date"] == date(2026, 11, 28)
    assert r["on_ekodiesel"]["net"] == 6.408
    assert r["pb98"]["net"] == 5.696
    assert r["on_ekoterm"]["net"] == 5.151 and "nieznany" not in r

def test_history_and_estimates():
    h = L.update_history([], date(2026, 11, 27), 5.047, date(2026, 11, 28))
    h = L.update_history(h, date(2026, 11, 28), 5.110, date(2026, 11, 28))
    h = L.update_history(h, date(2026, 11, 28), 5.110, date(2026, 11, 28))  # idempotentne
    assert len(h) == 2
    c = L.compute_estimates(h, date(2026, 11, 28), 8, 0.30, True)   # cennik zmienił się dziś
    assert c["today"] == L.retail_price(5.047, 8, .30) and c["tomorrow"] == L.retail_price(5.110, 8, .30)
    assert c["trend"] == "up" and c["delta_gr"] == 7
    c2 = L.compute_estimates(h, date(2026, 11, 29), 8, 0.30, True)  # brak zmiany dziś
    assert c2["today"] == c2["tomorrow"] and c2["trend"] == "flat"
    assert L.compute_estimates([], date.today(), 8, .3, True) is None
    one = L.compute_estimates(h[-1:], date(2026, 11, 28), 8, .3, True)
    assert one["wholesale_change_gr"] is None and one["today"] == one["tomorrow"]
