"""MCP SERVER minh hoạ — công bố tool `get_weather` và `get_forecast` qua giao thức MCP.

Khác với function calling: tool nằm ở một server ĐỘC LẬP. Server tự "khai
báo" tool của mình; bất kỳ MCP client nào (Claude Code, Claude Desktop,
Cursor, hoặc weather_client.py) cũng cắm vào dùng được mà không cần biết
code bên trong.

Schema của tool được TỰ ĐỘNG sinh ra từ type hints + docstring.

Chạy trực tiếp:
    pip install -r ../requirements.txt
    python weather_server.py

Đăng ký với Claude Code (làm 1 lần, dùng mãi):
    claude mcp add weather -- python /đường/dẫn/tới/weather_server.py
"""

from __future__ import annotations

import json
import random
from datetime import date, timedelta
from typing import Any

from mcp.server.mcpserver import MCPServer

mcp = MCPServer("weather")

# ==============================================================================
# 1. Thiết kế Mock DB cho thời tiết hiện tại & profile khí hậu để seed dự báo
# ==============================================================================
_CITY_ALIASES: dict[str, str] = {
    "hanoi": "Hanoi",
    "ha noi": "Hanoi",
    "hà nội": "Hanoi",
    "hn": "Hanoi",
    "haiphong": "Haiphong",
    "hai phong": "Haiphong",
    "hải phòng": "Haiphong",
    "danang": "Danang",
    "da nang": "Danang",
    "đà nẵng": "Danang",
    "hue": "Hue",
    "huế": "Hue",
    "nha trang": "Nha Trang",
    "nhatrang": "Nha Trang",
    "dalat": "Dalat",
    "da lat": "Dalat",
    "đà lạt": "Dalat",
    "ho chi minh": "Ho Chi Minh",
    "hồ chí minh": "Ho Chi Minh",
    "hcm": "Ho Chi Minh",
    "tphcm": "Ho Chi Minh",
    "saigon": "Ho Chi Minh",
    "sài gòn": "Ho Chi Minh",
    "can tho": "Can Tho",
    "cantho": "Can Tho",
    "cần thơ": "Can Tho",
}

_MOCK_CITIES: dict[str, dict[str, Any]] = {
    "Hanoi": {
        "display_name": "Hà Nội",
        "region": "Miền Bắc",
        "current": {
            "temp_c": 29,
            "feels_like_c": 31,
            "humidity_pct": 82,
            "condition": "trời mưa nhẹ",
            "wind_kmh": 12,
        },
        "climate": {
            "seed": 101,
            "base_min_c": 21,
            "base_max_c": 30,
            "base_humidity": 80,
            "conditions": [
                ("nắng nhẹ", 15),
                ("nhiều mây", 30),
                ("trời mưa nhẹ", 65),
                ("mưa rào rải rác", 75),
                ("âm u", 40),
            ],
        },
    },
    "Haiphong": {
        "display_name": "Hải Phòng",
        "region": "Miền Bắc",
        "current": {
            "temp_c": 31,
            "feels_like_c": 34,
            "humidity_pct": 84,
            "condition": "mưa rào",
            "wind_kmh": 16,
        },
        "climate": {
            "seed": 102,
            "base_min_c": 22,
            "base_max_c": 31,
            "base_humidity": 83,
            "conditions": [
                ("có mây, gió biển", 20),
                ("nhiều mây", 35),
                ("mưa rào", 75),
                ("mưa phùn nhẹ", 60),
                ("nắng gián đoạn", 25),
            ],
        },
    },
    "Danang": {
        "display_name": "Đà Nẵng",
        "region": "Miền Trung",
        "current": {
            "temp_c": 30,
            "feels_like_c": 32,
            "humidity_pct": 78,
            "condition": "nhiều mây",
            "wind_kmh": 14,
        },
        "climate": {
            "seed": 201,
            "base_min_c": 23,
            "base_max_c": 32,
            "base_humidity": 76,
            "conditions": [
                ("trời nắng đẹp", 10),
                ("ít mây", 15),
                ("nhiều mây", 30),
                ("mưa rào chiều tối", 65),
                ("gió biển mát", 20),
            ],
        },
    },
    "Hue": {
        "display_name": "Huế",
        "region": "Miền Trung",
        "current": {
            "temp_c": 28,
            "feels_like_c": 30,
            "humidity_pct": 85,
            "condition": "mưa nhỏ",
            "wind_kmh": 10,
        },
        "climate": {
            "seed": 202,
            "base_min_c": 21,
            "base_max_c": 29,
            "base_humidity": 85,
            "conditions": [
                ("mưa nhỏ", 70),
                ("nhiều mây", 45),
                ("mưa rào", 80),
                ("nắng nhẹ", 20),
                ("âm u có mưa phùn", 65),
            ],
        },
    },
    "Nha Trang": {
        "display_name": "Nha Trang",
        "region": "Miền Trung",
        "current": {
            "temp_c": 31,
            "feels_like_c": 33,
            "humidity_pct": 72,
            "condition": "nắng đẹp",
            "wind_kmh": 15,
        },
        "climate": {
            "seed": 203,
            "base_min_c": 24,
            "base_max_c": 32,
            "base_humidity": 72,
            "conditions": [
                ("trời quang, nắng đẹp", 5),
                ("ít mây", 15),
                ("có mây rải rác", 25),
                ("mưa rào thoáng qua", 55),
            ],
        },
    },
    "Dalat": {
        "display_name": "Đà Lạt",
        "region": "Tây Nguyên",
        "current": {
            "temp_c": 19,
            "feels_like_c": 18,
            "humidity_pct": 88,
            "condition": "se lạnh, có sương mù nhẹ",
            "wind_kmh": 8,
        },
        "climate": {
            "seed": 301,
            "base_min_c": 13,
            "base_max_c": 22,
            "base_humidity": 86,
            "conditions": [
                ("sáng sương mù, trưa nắng nhẹ", 20),
                ("trời mát, nhiều mây", 35),
                ("mưa phùn chiều", 70),
                ("se lạnh, ít mây", 15),
            ],
        },
    },
    "Ho Chi Minh": {
        "display_name": "Hồ Chí Minh",
        "region": "Miền Nam",
        "current": {
            "temp_c": 33,
            "feels_like_c": 36,
            "humidity_pct": 75,
            "condition": "nắng nóng, chiều có mưa rào",
            "wind_kmh": 13,
        },
        "climate": {
            "seed": 401,
            "base_min_c": 25,
            "base_max_c": 34,
            "base_humidity": 75,
            "conditions": [
                ("nắng nóng", 15),
                ("có mây, oi bức", 30),
                ("mưa rào bất chợt buổi chiều", 75),
                ("giông nhẹ chiều tối", 80),
                ("ít mây, nắng gắt", 10),
            ],
        },
    },
    "Can Tho": {
        "display_name": "Cần Thơ",
        "region": "Miền Nam",
        "current": {
            "temp_c": 32,
            "feels_like_c": 35,
            "humidity_pct": 79,
            "condition": "có mây, gió nhẹ",
            "wind_kmh": 11,
        },
        "climate": {
            "seed": 402,
            "base_min_c": 24,
            "base_max_c": 33,
            "base_humidity": 79,
            "conditions": [
                ("nắng nhẹ, gió sông mát", 20),
                ("nhiều mây", 35),
                ("mưa rào chiều", 70),
                ("nắng ấm", 15),
            ],
        },
    },
}

MAX_FORECAST_DAYS = 30


def _seed_forecast_db(days: int = MAX_FORECAST_DAYS) -> dict[str, list[dict[str, Any]]]:
    """Seed sẵn dữ liệu dự báo theo ngày (deterministic) cho toàn bộ thành phố trong Mock DB."""
    today = date.today()
    seeded: dict[str, list[dict[str, Any]]] = {}

    for city_key, meta in _MOCK_CITIES.items():
        climate = meta["climate"]
        rng = random.Random(climate["seed"])
        records: list[dict[str, Any]] = []

        for offset in range(days):
            day_date = today + timedelta(days=offset)
            condition, base_rain = rng.choice(climate["conditions"])
            temp_min = climate["base_min_c"] + rng.randint(-2, 2)
            temp_max = max(temp_min + 4, climate["base_max_c"] + rng.randint(-2, 2))
            rain_prob = max(0, min(100, base_rain + rng.randint(-10, 10)))
            humidity = max(45, min(98, climate["base_humidity"] + rng.randint(-8, 8)))
            wind_kmh = rng.randint(6, 22)

            records.append(
                {
                    "date": day_date.isoformat(),
                    "condition": condition,
                    "temp_min_c": temp_min,
                    "temp_max_c": temp_max,
                    "humidity_pct": humidity,
                    "rain_prob_pct": rain_prob,
                    "wind_kmh": wind_kmh,
                }
            )
        seeded[city_key] = records

    return seeded


_FORECAST_DB: dict[str, list[dict[str, Any]]] = _seed_forecast_db(MAX_FORECAST_DAYS)


def _resolve_city(city: str) -> str | None:
    """Chuẩn hoá tên thành phố (hỗ trợ cả tiếng Việt có dấu và không dấu)."""
    normalized = " ".join(city.strip().lower().split())
    if normalized in _CITY_ALIASES:
        return _CITY_ALIASES[normalized]
    for key in _MOCK_CITIES:
        if key.lower() == normalized:
            return key
    return None


# ==============================================================================
# 2. Các MCP Tool công bố ra ngoài
# ==============================================================================
@mcp.tool()
def get_weather(city: str) -> str:
    """Lấy thời tiết hiện tại của một thành phố từ Mock DB."""
    city_key = _resolve_city(city)
    if not city_key:
        available = [v["display_name"] for v in _MOCK_CITIES.values()]
        return json.dumps(
            {
                "error": f"Không có dữ liệu thời tiết cho '{city}'.",
                "available_cities": available,
            },
            ensure_ascii=False,
        )

    meta = _MOCK_CITIES[city_key]
    return json.dumps(
        {
            "city": meta["display_name"],
            "region": meta["region"],
            **meta["current"],
        },
        ensure_ascii=False,
    )


@mcp.tool()
def get_forecast(city: str, days: int = 7) -> str:
    """Lấy dự báo thời tiết nhiều ngày (1 đến 30 ngày) của một thành phố từ Mock DB."""
    city_key = _resolve_city(city)
    if not city_key:
        available = [v["display_name"] for v in _MOCK_CITIES.values()]
        return json.dumps(
            {
                "error": f"Không có dữ liệu dự báo cho '{city}'.",
                "available_cities": available,
            },
            ensure_ascii=False,
        )

    clamped_days = max(1, min(int(days), MAX_FORECAST_DAYS))
    meta = _MOCK_CITIES[city_key]
    daily = _FORECAST_DB[city_key][:clamped_days]

    temps_min = [d["temp_min_c"] for d in daily]
    temps_max = [d["temp_max_c"] for d in daily]
    rainy_days = sum(1 for d in daily if d["rain_prob_pct"] >= 50)

    payload: dict[str, Any] = {
        "city": meta["display_name"],
        "region": meta["region"],
        "days": len(daily),
        "summary": {
            "temp_min_c": min(temps_min),
            "temp_max_c": max(temps_max),
            "avg_temp_c": round(
                sum((lo + hi) / 2 for lo, hi in zip(temps_min, temps_max)) / len(daily),
                1,
            ),
            "rainy_days_count": rainy_days,
        },
        "daily_forecast": daily,
    }
    return json.dumps(payload, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run()  # mặc định chạy qua stdio
