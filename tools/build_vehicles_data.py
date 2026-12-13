#!/usr/bin/env python3
"""Собирает снимок каталога автомобилей из публичного Wiki API NOVA RP.

Источник: https://wiki.nova-rp.com/api/proxy/public/wiki/vehicles
(публичный, без авторизации; лимит прокси — 600 запросов/мин, тут ~15 запросов).

На выходе: vehicles-data.js рядом с index.html —
window.NOVA_VEHICLE_CATALOG = {generated, source, vehicles: [...]}.

Запуск (Windows):  python tools\\build_vehicles_data.py
Файл не править руками — пересобирать этим скриптом.
"""
import json
import sys
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

API = "https://wiki.nova-rp.com/api/proxy/public/wiki/vehicles"
TUNING_API = "https://wiki.nova-rp.com/api/proxy/public/wiki/catalog/tuning"
PER_PAGE = 100  # максимум, который принимает API (validation.max.numeric выше 100)

KEEP = [
    "id", "model", "name", "real_name", "image",
    "price", "sharing_price", "showroom_price", "in_showroom",
    "type", "class", "tank_size", "consumption",
    "truck_size", "weight_limit", "is_electro", "source", "is_gta",
]


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "nova-rp-tuning-data-builder/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_page(page: int) -> dict:
    return get_json(f"{API}?page={page}&per_page={PER_PAGE}")


def fetch_unique_tuning_ids() -> tuple[set, set]:
    """Каталог тюнинга отдаётся весь одним ответом (пагинация игнорируется).
    Машины с уникальными деталями (category=kits) помечаем для фильтра, NC-цены в снимок не берём."""
    payload = get_json(TUNING_API)
    ids, models = set(), set()
    for item in payload.get("data") or []:
        if item.get("category") != "kits":
            continue
        vehicle = item.get("vehicle") or {}
        if vehicle.get("id"):
            ids.add(vehicle["id"])
        if item.get("model"):
            models.add(str(item["model"]).lower())
    print(f"tuning catalog: {len(payload.get('data') or [])} позиций, "
          f"уникальный тюнинг у {len(ids)} машин по id", flush=True)
    return ids, models


def main() -> int:
    vehicles = []
    page = 1
    last_page = 1
    while page <= last_page:
        payload = fetch_page(page)
        last_page = int(payload.get("last_page") or page)
        for item in payload.get("data") or []:
            slim = {k: item.get(k) for k in KEEP if item.get(k) is not None}
            vehicles.append(slim)
        print(f"page {page}/{last_page}: +{len(payload.get('data') or [])} (всего {len(vehicles)})", flush=True)
        page += 1

    ut_ids, ut_models = fetch_unique_tuning_ids()
    for v in vehicles:
        if v.get("id") in ut_ids or str(v.get("model", "")).lower() in ut_models:
            v["ut"] = True

    out = Path(__file__).resolve().parent.parent / "vehicles-data.js"
    catalog = {
        "generated": date.today().isoformat(),
        "source": "https://wiki.nova-rp.com/api/proxy/public/wiki/vehicles",
        "vehicles": vehicles,
    }
    body = json.dumps(catalog, ensure_ascii=False, separators=(",", ":"))
    header = (
        "// Сгенерировано из Wiki API NOVA RP скриптом tools/build_vehicles_data.py\n"
        "// Не править руками — пересобрать скриптом. Источник данных: wiki.nova-rp.com\n"
    )
    out.write_text(header + "window.NOVA_VEHICLE_CATALOG=" + body + ";\n", encoding="utf-8")

    def eff_price(v):
        return v.get("showroom_price") if v.get("in_showroom") else v.get("price")

    print(f"ИТОГО: {len(vehicles)} машин, с ценой: {sum(1 for v in vehicles if eff_price(v))}, "
          f"в автосалоне: {sum(1 for v in vehicles if v.get('in_showroom'))}")
    print("types:", dict(Counter(str(v.get('type')) for v in vehicles)))
    print("classes:", dict(Counter(str(v.get('class')) for v in vehicles)))
    print(f"{out} ({out.stat().st_size} байт)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
