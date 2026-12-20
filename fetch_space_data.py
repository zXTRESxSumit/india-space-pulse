"""Fetch live Indian space launch and orbital telemetry."""

import json
import math
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

MU_EARTH = 398600.4418  # km^3 / s^2
R_EARTH = 6378.137      # km
HEADERS = {"User-Agent": "IndiaSpacePulse/1.0"}

NON_INDIAN_EXCLUDE = ("GEOS-", "MIDORI", "MEGSAT", "TIUNGSAT", "FIREFLY ALPHA", "GALILEO", "GSAT0")
DEBRIS_TOKENS = (" R/B", " DEB", "COOLANT")

PROVIDER_LINKS = {
    "Indian Space Research Organization": "https://www.isro.gov.in",
    "Skyroot Aerospace": "https://skyroot.in",
    "Agnikul Cosmos": "https://agnikul.in",
}


def compute_orbit(mean_motion_rev_day: float, ecc: float) -> dict:
    """Derive orbital period, perigee/apogee altitude, and speed from OMM elements."""
    period_s = 86400.0 / mean_motion_rev_day
    omega = (2.0 * math.pi * mean_motion_rev_day) / 86400.0
    semi_major_km = (MU_EARTH / (omega ** 2)) ** (1.0 / 3.0)
    perigee_km = semi_major_km * (1.0 - ecc) - R_EARTH
    apogee_km = semi_major_km * (1.0 + ecc) - R_EARTH
    velocity_kms = math.sqrt(MU_EARTH / semi_major_km)
    return {
        "period_min": round(period_s / 60.0, 2),
        "perigee_km": round(perigee_km, 1),
        "apogee_km": round(apogee_km, 1),
        "velocity_kms": round(velocity_kms, 2),
    }


def fetch_json(url: str, retries: int = 3, timeout: int = 30) -> object:
    req = urllib.request.Request(url, headers=HEADERS)
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
            print(f"[warn] attempt {attempt}/{retries} failed for {url}: {exc}")
            if attempt < retries:
                time.sleep(2 * attempt)
    raise last_err


def fetch_launches() -> dict:
    urls = [
        "https://ll.thespacedevs.com/2.2.0/launch/?location__ids=14&limit=15&ordering=-net",
        "https://ll.thespacedevs.com/2.2.0/launch/?search=Vikram&limit=5",
    ]
    seen = {}
    for u in urls:
        data = fetch_json(u)
        for item in data.get("results", []):
            lid = item.get("id")
            if lid and lid not in seen:
                seen[lid] = item

    now_iso = datetime.now(timezone.utc).isoformat()
    upcoming, recent = [], []
    for item in seen.values():
        lsp_obj = item.get("launch_service_provider") or {}
        lsp = lsp_obj.get("name", "Unknown")
        status = (item.get("status") or {}).get("abbrev", "TBD")
        mission = item.get("mission") or {}
        info_urls = item.get("info_urls") or []
        official_url = (info_urls[0].get("url") if info_urls else None) or PROVIDER_LINKS.get(lsp, "https://www.isro.gov.in")
        entry = {
            "name": item.get("name", "Unknown"),
            "net": item.get("net", ""),
            "status": status,
            "provider": lsp,
            "provider_logo": lsp_obj.get("logo_url") or "",
            "image_url": item.get("image") or "",
            "pad": (item.get("pad") or {}).get("name", "Sriharikota"),
            "mission": mission.get("description") or "Orbital launch mission.",
            "official_url": official_url,
        }
        if entry["net"] > now_iso or status in ("TBD", "TBC", "Go"):
            upcoming.append(entry)
        else:
            recent.append(entry)

    upcoming.sort(key=lambda x: x["net"])
    recent.sort(key=lambda x: x["net"], reverse=True)
    return {"upcoming": upcoming[:8], "recent": recent[:10]}


def is_indian_spacecraft(name: str, prefix: str) -> bool:
    if any(tok in name for tok in NON_INDIAN_EXCLUDE) or any(tok in name for tok in DEBRIS_TOKENS):
        return False
    if prefix == "EOS-" and not name.startswith("EOS-"):
        return False
    if prefix == "GSAT" and not name.startswith("GSAT-"):
        return False
    if prefix == "FIREFLY" and not name.startswith("FIREFLY-"):
        return False
    return True


def fetch_satellites() -> list:
    prefixes = [("CARTOSAT", "ISRO"), ("EOS-", "ISRO"), ("FIREFLY", "Pixxel"), ("GSAT", "ISRO")]
    sats = []
    seen_norad = set()

    for prefix, operator in prefixes:
        try:
            rows = fetch_json(f"https://celestrak.org/NORAD/elements/gp.php?NAME={prefix}&FORMAT=JSON")
        except Exception as exc:
            print(f"[warn] skipping CelesTrak prefix {prefix}: {exc}")
            continue
        for r in rows:
            name = r.get("OBJECT_NAME", "")
            norad = r.get("NORAD_CAT_ID")
            if not norad or norad in seen_norad:
                continue
            if not is_indian_spacecraft(name, prefix):
                continue
            mm = float(r.get("MEAN_MOTION", 0))
            ecc = float(r.get("ECCENTRICITY", 0))
            if mm <= 0:
                continue
            orbit = compute_orbit(mm, ecc)
            if orbit["perigee_km"] < 100:
                continue
            seen_norad.add(norad)
            orbit_type = "GEO" if orbit["perigee_km"] > 30000 else ("MEO" if orbit["perigee_km"] > 2000 else "LEO")
            sats.append({
                "name": name,
                "norad_id": norad,
                "object_id": r.get("OBJECT_ID", ""),
                "operator": operator,
                "orbit_type": orbit_type,
                "inclination_deg": round(float(r.get("INCLINATION", 0)), 2),
                "epoch": r.get("EPOCH", ""),
                **orbit,
            })

    sats.sort(key=lambda s: (s["operator"] != "Pixxel", s["perigee_km"]))
    return sats


def run_self_test() -> None:
    res = compute_orbit(15.49639368, 0.0007)
    assert 92.5 < res["period_min"] < 93.5, f"Unexpected period: {res}"
    assert 405.0 < res["perigee_km"] < 425.0, f"Unexpected perigee: {res}"
    print("Self-test passed:", res)


def main() -> None:
    if "--self-test" in sys.argv:
        run_self_test()
        return

    out_dir = Path(__file__).parent / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "india_space_pulse.json"
    prev = {}
    if out_file.exists():
        try:
            prev = json.loads(out_file.read_text(encoding="utf-8"))
        except Exception:
            prev = {}

    sats = fetch_satellites()
    if not sats and prev.get("satellites"):
        print("[warn] CelesTrak returned no satellites; keeping previous cached list.")
        sats = prev["satellites"]

    payload = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "sources": {
            "launches": "https://ll.thespacedevs.com/2.2.0/launch/",
            "orbits": "https://celestrak.org/NORAD/elements/gp.php",
        },
        "launches": fetch_launches(),
        "satellites": sats,
    }
    out_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"Saved {out_file} | upcoming={len(payload['launches']['upcoming'])} "
        f"recent={len(payload['launches']['recent'])} satellites={len(payload['satellites'])}"
    )


if __name__ == "__main__":
    main()
