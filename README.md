# Paliwa PL – ceny i prognoza paliw dla Home Assistant

Integracja z konfiguracją z poziomu UI. Pokazuje:

| Encja (przykład dla Pb95)      | Znaczenie |
| ------------------------------ | --------- |
| `sensor.paliwa_pb95_hurt_netto`  | Hurtowa cena ORLEN netto (zł/l) |
| `sensor.paliwa_pb95_cena_dzis`   | Szacowana maksymalna cena na stacji **dziś** (zł/l) |
| `sensor.paliwa_pb95_cena_jutro`  | **Prognoza** maksymalnej ceny na stacji **jutro** (zł/l) |
| `sensor.paliwa_pb95_zmiana`      | Zmiana jutro vs dziś (gr/l); atrybut `trend`: up / down / flat |

Analogicznie dla `pb98`, `on_ekodiesel`, `on_arktyczny` (oraz `on_ekoterm` – tylko hurt i zmiana).

## Jak to liczy

Maksymalna cena z programu CPN to:

    (średnia cena hurtowa netto + 0,30 zł marży) × (1 + VAT)

Cena maksymalna na dzień D wynika z hurtu z D-1, więc **dzisiejszy cennik hurtowy ORLEN
pozwala przewidzieć jutrzejszy limit** – to jest „prognoza”. Wzór sprawdzony na danych z kwietnia 2026
(hurt Pb95 5212 zł/m³ → limit 5,95 zł; ON 5953 zł/m³ → 6,75 zł), ale to **szacunek**: rząd liczy średnią
z kilku dostawców, a stacje mogą sprzedawać taniej niż limit. Dane hurtowe: nieoficjalne publiczne API
ORLEN (`tool.orlen.pl`), bez klucza.

Pełną historię integracja zbiera sama – po pierwszym uruchomieniu `cena_dzis` = `cena_jutro` i brak zmiany,
a pełne dane pojawią się po pierwszej zmianie cennika hurtowego.

## Instalacja

**HACS:** wrzuć repo na GitHub → HACS → ⋮ → Repozytoria niestandardowe → URL, kategoria *Integracja* → Pobierz → restart.
**Ręcznie:** skopiuj `custom_components/paliwa_pl` do `/config/custom_components/` i zrestartuj HA.

Potem: Ustawienia → Urządzenia i usługi → Dodaj integrację → **Paliwa PL**.
Zmiana VAT / marży / produktów: *Konfiguruj* przy integracji.

> Gdy CPN wygaśnie, ustaw VAT **23%** i marżę **0** – wtedy „cena” to hurt brutto, nie limit.

## Karta na dashboard

```yaml
type: entities
title: Paliwa
entities:
  - type: section
    label: Pb95
  - sensor.paliwa_pb95_cena_dzis
  - sensor.paliwa_pb95_cena_jutro
  - sensor.paliwa_pb95_zmiana
  - type: section
    label: ON
  - sensor.paliwa_on_ekodiesel_cena_dzis
  - sensor.paliwa_on_ekodiesel_cena_jutro
  - sensor.paliwa_on_ekodiesel_zmiana
```

## Automatyzacja: powiadomienie, gdy jutro będzie taniej

```yaml
alias: Paliwo jutro taniej
trigger:
  - platform: state
    entity_id: sensor.paliwa_pb95_zmiana
condition:
  - condition: numeric_state
    entity_id: sensor.paliwa_pb95_zmiana
    below: -2
action:
  - service: notify.notify
    data:
      message: >
        Pb95 jutro ok. {{ states('sensor.paliwa_pb95_cena_jutro') }} zł/l
        ({{ states('sensor.paliwa_pb95_zmiana') }} gr). Warto poczekać z tankowaniem.
```

## Ograniczenia

- API ORLEN jest nieoficjalne i chronione WAF-em – nie ustawiaj odświeżania częściej niż co 30 min.
- Prognoza dotyczy tylko następnego dnia; brak prognozy tygodniowej (e-petrol nie ma API).
- Weekendy: limity na sob–pon ogłaszane są w piątek, więc szacunek w tych dniach bywa przybliżony.
