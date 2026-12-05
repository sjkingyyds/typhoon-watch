"""Build a snapshot from the Zhejiang Water Resources Department feed."""
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://typhoon.slt.zj.gov.cn"


def get(path):
    response = subprocess.check_output([
        "curl", "--fail", "--silent", "--show-error", "--max-time", "25",
        f"{BASE}/Api/{path}",
    ])
    return json.loads(response)


def point(item):
    lon, lat = float(item["lng"]), float(item["lat"])
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise ValueError("Invalid path coordinates")
    datetime.strptime(item["time"], "%Y-%m-%d %H:%M:%S")
    return {"lon": lon, "lat": lat, "time": item["time"]}


def storm(summary):
    identifier = str(summary["tfid"])
    if not re.fullmatch(r"\d{6,8}", identifier):
        raise ValueError("Invalid typhoon ID")
    detail = get(f"TyphoonInfo/{identifier}")
    items = sorted(detail["points"], key=lambda item: item["time"])
    latest = items[-1]
    forecast = next((a for a in latest.get("forecast") or [] if a["tm"] == "中国"), None)
    return {
        "id": identifier, "name": detail["name"],
        "observations": [point(item) for item in items],
        "forecast": sorted(
            (point(item) for item in (forecast or {}).get("forecastpoints", [])
             if item["time"] > latest["time"]),
            key=lambda item: item["time"],
        ),
        "speed": latest.get("speed"), "power": latest.get("power"),
        "direction": latest.get("movedirection"), "movement": latest.get("movespeed"),
    }


def snapshot():
    active = get("TyhoonActivity")
    if not isinstance(active, list):
        raise ValueError("Expected an activity list")
    return {
        "source": BASE,
        "fetchedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "storms": [storm(item) for item in active],
    }


if __name__ == "__main__":
    result = snapshot()
    Path(sys.argv[1]).write_text(json.dumps(result, ensure_ascii=False) + "\n", encoding="utf-8")
