"""Function Calling với Open-Meteo API thật qua provider bên thứ 3 (chuẩn OpenAI).

Hỗ trợ gọi model Gemini thông qua bất kỳ provider/gateway bên thứ 3 nào tương thích
OpenAI API (ví dụ: OpenRouter, LiteLLM Proxy, MegaLLM, v.v.) bằng API key riêng của
provider đó.

Cấu hình biến môi trường (hoặc đặt trong file .env):
    LLM_API_KEY=...                         # Key do provider bên thứ 3 cấp
    LLM_BASE_URL=https://openrouter.ai/api/v1  # Base URL của provider
    LLM_MODEL=google/gemini-2.5-flash       # Tên model theo quy ước của provider

Cách chạy:
    pip install openai python-dotenv
    python weather_function_calling.py
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from openai import OpenAI

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

# ==============================================================================
# 1. Cấu hình Provider bên thứ 3 (OpenAI-compatible)
# ==============================================================================
API_KEY = (
    os.getenv("LLM_API_KEY")
    or os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENAI_API_KEY")
)
BASE_URL = (
    os.getenv("LLM_BASE_URL")
    or os.getenv("OPENAI_BASE_URL")
    or "https://openrouter.ai/api/v1"
)
MODEL = os.getenv("LLM_MODEL") or "google/gemini-2.5-flash"

SYSTEM_INSTRUCTION = (
    "Bạn là trợ lý thời tiết thân thiện, trả lời bằng tiếng Việt tự nhiên. "
    "Dùng emoji phù hợp (🌧️ 🌤️ 💨 💧 ☀️). "
    "Tóm tắt ngắn gọn, dễ hiểu, có cấu trúc rõ ràng và đưa ra lời khuyên thực tế "
    "(ví dụ: mang ô, mặc áo khoác, ...). "
    "Nếu người dùng hỏi dự báo dài hơn 16 ngày, hãy nêu rõ giới hạn dữ liệu của Open-Meteo."
)

# ==============================================================================
# 2. Helper gọi Open-Meteo API (miễn phí, không cần API key)
# ==============================================================================
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

WMO_WEATHER_CODES: dict[int, str] = {
    0: "Trời quang",
    1: "Chủ yếu quang đãng",
    2: "Có mây rải rác",
    3: "Nhiều mây",
    45: "Sương mù",
    48: "Sương mù đóng băng",
    51: "Mưa phùn nhẹ",
    53: "Mưa phùn vừa",
    55: "Mưa phùn dày",
    56: "Mưa phùn băng nhẹ",
    57: "Mưa phùn băng dày",
    61: "Mưa nhẹ",
    63: "Mưa vừa",
    65: "Mưa to",
    66: "Mưa băng nhẹ",
    67: "Mưa băng nặng",
    71: "Tuyết rơi nhẹ",
    73: "Tuyết rơi vừa",
    75: "Tuyết rơi dày",
    77: "Mưa tuyết hạt",
    80: "Mưa rào nhẹ",
    81: "Mưa rào vừa",
    82: "Mưa rào rất to",
    85: "Mưa tuyết rào nhẹ",
    86: "Mưa tuyết rào nặng",
    95: "Giông bão",
    96: "Giông bão kèm mưa đá nhẹ",
    99: "Giông bão kèm mưa đá nặng",
}


def _http_get_json(base_url: str, params: dict[str, Any], timeout: int = 10) -> dict[str, Any]:
    """Gửi HTTP GET request và parse JSON bằng thư viện chuẩn Python."""
    query = urllib.parse.urlencode(params)
    url = f"{base_url}?{query}"
    req = urllib.request.Request(url, headers={"User-Agent": "weather-agent/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _describe_weather_code(code: int | None) -> str:
    if code is None:
        return "Không xác định"
    return WMO_WEATHER_CODES.get(int(code), f"Mã thời tiết {code}")


def _wind_direction_text(degrees: float | None) -> str:
    if degrees is None:
        return "Không rõ"
    directions = ["Bắc", "Đông Bắc", "Đông", "Đông Nam", "Nam", "Tây Nam", "Tây", "Tây Bắc"]
    idx = round((degrees % 360) / 45) % 8
    return directions[idx]


def _geocode_city(city: str) -> dict[str, Any] | None:
    """Chuyển tên thành phố thành tọa độ (lat, lon) qua Open-Meteo Geocoding API."""
    data = _http_get_json(
        GEOCODING_URL,
        {"name": city, "count": 1, "language": "vi", "format": "json"},
    )
    results = data.get("results") or []
    if not results:
        return None
    top = results[0]
    return {
        "name": top.get("name", city),
        "country": top.get("country", ""),
        "latitude": top["latitude"],
        "longitude": top["longitude"],
        "timezone": top.get("timezone", "auto"),
    }


# ==============================================================================
# 3. Các Tool thực thi thật với Open-Meteo
# ==============================================================================
def get_weather(city: str) -> str:
    """Lấy thời tiết hiện tại của một thành phố từ Open-Meteo."""
    loc = _geocode_city(city)
    if not loc:
        return json.dumps(
            {"error": f"Không tìm thấy tọa độ cho thành phố '{city}'."},
            ensure_ascii=False,
        )

    data = _http_get_json(
        FORECAST_URL,
        {
            "latitude": loc["latitude"],
            "longitude": loc["longitude"],
            "timezone": "auto",
            "current": (
                "temperature_2m,relative_humidity_2m,apparent_temperature,"
                "weather_code,wind_speed_10m,wind_direction_10m"
            ),
        },
    )
    current = data.get("current", {})
    payload = {
        "source": "Open-Meteo",
        "city": loc["name"],
        "country": loc["country"],
        "time": current.get("time"),
        "temperature_c": current.get("temperature_2m"),
        "feels_like_c": current.get("apparent_temperature"),
        "humidity_pct": current.get("relative_humidity_2m"),
        "weather": _describe_weather_code(current.get("weather_code")),
        "wind": {
            "speed_kmh": current.get("wind_speed_10m"),
            "direction": _wind_direction_text(current.get("wind_direction_10m")),
        },
    }
    return json.dumps(payload, ensure_ascii=False)


def get_weather_forecast(city: str, days: int = 7) -> str:
    """Lấy dự báo thời tiết theo ngày từ Open-Meteo (tối đa 16 ngày)."""
    loc = _geocode_city(city)
    if not loc:
        return json.dumps(
            {"error": f"Không tìm thấy tọa độ cho thành phố '{city}'."},
            ensure_ascii=False,
        )

    requested_days = int(days)
    clamped_days = max(1, min(requested_days, 16))

    data = _http_get_json(
        FORECAST_URL,
        {
            "latitude": loc["latitude"],
            "longitude": loc["longitude"],
            "timezone": "auto",
            "forecast_days": clamped_days,
            "daily": (
                "weather_code,temperature_2m_max,temperature_2m_min,"
                "precipitation_probability_max,precipitation_sum,wind_speed_10m_max"
            ),
        },
    )

    daily = data.get("daily", {})
    dates = daily.get("time", [])
    codes = daily.get("weather_code", [])
    t_max = daily.get("temperature_2m_max", [])
    t_min = daily.get("temperature_2m_min", [])
    rain_prob = daily.get("precipitation_probability_max", [])
    rain_sum = daily.get("precipitation_sum", [])
    wind_max = daily.get("wind_speed_10m_max", [])

    daily_forecast = []
    for i, date_str in enumerate(dates):
        daily_forecast.append(
            {
                "date": date_str,
                "weather": _describe_weather_code(codes[i] if i < len(codes) else None),
                "temp_min_c": t_min[i] if i < len(t_min) else None,
                "temp_max_c": t_max[i] if i < len(t_max) else None,
                "rain_prob_pct": rain_prob[i] if i < len(rain_prob) else None,
                "precipitation_mm": rain_sum[i] if i < len(rain_sum) else None,
                "wind_max_kmh": wind_max[i] if i < len(wind_max) else None,
            }
        )

    valid_min = [x for x in t_min if x is not None]
    valid_max = [x for x in t_max if x is not None]
    rainy_days = sum(1 for p in rain_prob if p is not None and p >= 50)

    payload: dict[str, Any] = {
        "source": "Open-Meteo",
        "city": loc["name"],
        "country": loc["country"],
        "requested_days": requested_days,
        "returned_days": len(daily_forecast),
        "summary": {
            "temp_min_c": min(valid_min) if valid_min else None,
            "temp_max_c": max(valid_max) if valid_max else None,
            "rainy_days_count": rainy_days,
            "total_precipitation_mm": round(sum(x for x in rain_sum if x is not None), 1),
        },
        "daily_forecast": daily_forecast,
    }
    if requested_days > 16:
        payload["note"] = (
            "Open-Meteo Forecast API chỉ hỗ trợ dự báo chi tiết tối đa 16 ngày; "
            "dữ liệu trả về là 16 ngày gần nhất."
        )

    return json.dumps(payload, ensure_ascii=False)


# ==============================================================================
# 4. Khai báo Tool Schema (chuẩn OpenAI) & Tool Registry
# ==============================================================================
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Lấy thời tiết hiện tại của một thành phố bằng Open-Meteo.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "Tên thành phố (ví dụ: Hà Nội, Đà Nẵng, Ho Chi Minh City)",
                    }
                },
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather_forecast",
            "description": (
                "Lấy dự báo thời tiết nhiều ngày (từ 1 đến 16 ngày) của một thành phố "
                "bằng Open-Meteo."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "Tên thành phố cần dự báo thời tiết",
                    },
                    "days": {
                        "type": "integer",
                        "description": "Số ngày cần dự báo (mặc định 7, tối đa 16)",
                        "default": 7,
                    },
                },
                "required": ["city"],
            },
        },
    },
]

TOOL_REGISTRY = {
    "get_weather": get_weather,
    "get_weather_forecast": get_weather_forecast,
}


# ==============================================================================
# 5. Vòng lặp ReAct / Function Calling
# ==============================================================================
def _get_client() -> OpenAI:
    if not API_KEY:
        raise RuntimeError(
            "Thiếu API key! Hãy đặt biến môi trường LLM_API_KEY "
            "(hoặc OPENROUTER_API_KEY / OPENAI_API_KEY) trước khi chạy."
        )
    return OpenAI(api_key=API_KEY, base_url=BASE_URL)


def run(prompt: str, max_steps: int = 5) -> str:
    """Gửi prompt tới Gemini qua provider bên thứ 3 và tự động chạy vòng lặp tool."""
    client = _get_client()
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_INSTRUCTION},
        {"role": "user", "content": prompt},
    ]

    for _ in range(max_steps):
        resp = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )
        msg = resp.choices[0].message
        assistant_msg: dict[str, Any] = {"role": "assistant", "content": msg.content or ""}
        if msg.tool_calls:
            assistant_msg["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in msg.tool_calls
            ]
        messages.append(assistant_msg)

        # Không còn yêu cầu gọi tool -> trả lời cuối
        if not msg.tool_calls:
            return msg.content or ""

        # Thực thi từng tool model yêu cầu
        for tc in msg.tool_calls:
            fn_name = tc.function.name
            try:
                fn_args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                fn_args = {}

            print(f"  [model yêu cầu] {fn_name}({fn_args})")
            tool_fn = TOOL_REGISTRY.get(fn_name)
            if not tool_fn:
                result = json.dumps(
                    {"error": f"Tool '{fn_name}' không tồn tại."}, ensure_ascii=False
                )
            else:
                try:
                    result = tool_fn(**fn_args)
                except (urllib.error.URLError, TimeoutError) as exc:
                    result = json.dumps(
                        {"error": f"Lỗi kết nối Open-Meteo: {exc}"}, ensure_ascii=False
                    )
                except Exception as exc:
                    result = json.dumps(
                        {"error": f"Lỗi khi chạy tool '{fn_name}': {exc}"},
                        ensure_ascii=False,
                    )

            print(f"  [app thực thi]  -> {result[:220]}{'...' if len(result) > 220 else ''}")
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result,
                }
            )

    return "Đã vượt quá số bước gọi tool tối đa mà chưa có câu trả lời cuối."


if __name__ == "__main__":
    question = "Thời tiết Hà Nội hôm nay và dự báo 7 ngày tới thế nào?"
    print(f"Provider: {BASE_URL} | Model: {MODEL}")
    print(f"User: {question}\n")
    print("Trả lời:", run(question))
