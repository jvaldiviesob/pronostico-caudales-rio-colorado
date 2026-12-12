#!/usr/bin/env python3
"""Fetch a basin rainfall forecast and route conceptual runoff for the dashboard."""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config.json"
API_URL = "https://api.open-meteo.com/v1/gfs"
SANTIAGO = ZoneInfo("America/Santiago")


def fetch_point(point: dict) -> dict:
    query = urlencode(
        {
            "latitude": point["latitude"],
            "longitude": point["longitude"],
            "hourly": "precipitation",
            "forecast_days": 2,
            "timezone": "UTC",
            "precipitation_unit": "mm",
        }
    )
    request = Request(f"{API_URL}?{query}", headers={"User-Agent": "pronostico-caudales/0.1"})
    with urlopen(request, timeout=45) as response:
        payload = json.load(response)
    if "hourly" not in payload or "time" not in payload["hourly"]:
        raise ValueError(f"Open-Meteo no devolvió datos horarios para {point['name']}")
    return payload


def triangular_kernel(lag_hours: float, base_hours: float) -> list[float]:
    """Discrete, unit-volume triangular response beginning at the lag time."""
    lag = max(0.0, lag_hours)
    base = max(lag + 1.0, base_hours)
    raw = []
    for hour in range(math.ceil(base) + 1):
        if hour < lag or hour > base:
            raw.append(0.0)
        elif hour <= (lag + base) / 2:
            raw.append((hour - lag) / max((base - lag) / 2, 1e-9))
        else:
            raw.append((base - hour) / max((base - lag) / 2, 1e-9))
    total = sum(raw)
    if total <= 0:
        raise ValueError("El hidrograma unitario tiene suma cero")
    return [value / total for value in raw]


def build_forecast(config: dict) -> dict:
    points = config["rainfall_points"]
    payloads = [(point, fetch_point(point)) for point in points]
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    by_point: list[dict[datetime, float]] = []
    for point, payload in payloads:
        hourly = payload["hourly"]
        index = {
            datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc): float(amount or 0.0)
            for stamp, amount in zip(hourly["time"], hourly["precipitation"])
        }
        by_point.append(index)

    forecast_hours = int(config["forecast_hours"])
    stamps = [now + timedelta(hours=i) for i in range(forecast_hours)]
    rain = []
    for stamp in stamps:
        available = [series[stamp] for series in by_point if stamp in series]
        if not available:
            raise ValueError(f"No hay precipitación pronosticada para {stamp.isoformat()}")
        rain.append(sum(available) / len(available))

    # SCS-CN event runoff depth. The CN and initial abstraction are assumptions;
    # this simple transformation does not represent snowmelt or soil-moisture state.
    cn = float(config["curve_number"])
    if not 1 <= cn <= 100:
        raise ValueError("curve_number debe estar entre 1 y 100")
    storage_mm = 25400.0 / cn - 254.0
    initial_abstraction_mm = 0.2 * storage_mm
    cumulative_rain = 0.0
    cumulative_runoff = 0.0
    excess_depths = []
    for hourly_rain in rain:
        cumulative_rain += max(0.0, hourly_rain)
        if cumulative_rain <= initial_abstraction_mm:
            event_runoff = 0.0
        else:
            event_runoff = (cumulative_rain - initial_abstraction_mm) ** 2 / (
                cumulative_rain + 0.8 * storage_mm
            )
        excess_depths.append(max(0.0, event_runoff - cumulative_runoff))
        cumulative_runoff = event_runoff

    area_m2 = float(config["basin_area_km2"]) * 1_000_000.0
    excess_volumes_m3 = [depth_mm * area_m2 / 1000.0 for depth_mm in excess_depths]
    kernel = triangular_kernel(float(config["routing_lag_hours"]), float(config["routing_base_hours"]))
    output_hours = forecast_hours + len(kernel) - 1; routed_m3s = [0.0] * output_hours; stamps.extend(now + timedelta(hours=i) for i in range(forecast_hours, output_hours)); rain.extend([0.0] * (output_hours - forecast_hours)); excess_depths.extend([0.0] * (output_hours - forecast_hours))
    for input_hour, volume in enumerate(excess_volumes_m3):
        for offset, fraction in enumerate(kernel):
            output_hour = input_hour + offset
            if output_hour < output_hours:
                routed_m3s[output_hour] += volume * fraction / 3600.0

    baseflow = float(config["initial_baseflow_m3s"])
    result = []
    for stamp, rainfall, runoff_depth, q_runoff in zip(stamps, rain, excess_depths, routed_m3s):
        result.append(
            {
                "time_utc": stamp.isoformat().replace("+00:00", "Z"),
                "time_local": stamp.astimezone(SANTIAGO).isoformat(),
                "precipitation_mm": round(rainfall, 3),
                "effective_rain_mm": round(runoff_depth, 4),
                "discharge_m3s": round(baseflow + q_runoff, 3),
            }
        )

    return {
        "status": "preliminar",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "valid_from_utc": stamps[0].isoformat().replace("+00:00", "Z"),
        "valid_to_utc": stamps[-1].isoformat().replace("+00:00", "Z"),
        "basin": config["name"],
        "control_point": "Río Colorado antes de la confluencia con Río Maipo",
        "model": "Prototipo conceptual lluvia–escorrentía (SCS-CN + hidrograma triangular), no calibrado",
        "weather_source": "Open-Meteo GFS API; promedio de precipitación horaria en dos puntos de la cuenca",
        "parameters": {
            "basin_area_km2": config["basin_area_km2"],
            "curve_number": cn,
            "initial_baseflow_m3s": baseflow,
            "routing_lag_hours": config["routing_lag_hours"],
            "routing_base_hours": config["routing_base_hours"],
            "rainfall_points": points,
        },
        "total_rainfall_24h_mm": round(sum(rain), 2),
        "peak_discharge_m3s": round(max(row["discharge_m3s"] for row in result), 3),
        "peak_time_utc": max(result, key=lambda row: row["discharge_m3s"])["time_utc"],
        "forecast": result,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "site/data/forecast.json")
    args = parser.parse_args()
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    try:
        data = build_forecast(config)
    except Exception as exc:  # Keep the workflow log useful if a provider call fails.
        print(f"No se pudo generar el pronóstico: {exc}", file=sys.stderr)
        return 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"Forecast OK: {len(data['forecast'])} horas; lluvia {data['total_rainfall_24h_mm']} mm; "
        f"Q pico {data['peak_discharge_m3s']} m³/s ({data['peak_time_utc']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
