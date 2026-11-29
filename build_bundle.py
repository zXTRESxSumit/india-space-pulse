"""Package static site bundle for deployment and generate a factual brief."""

import json
import shutil
from pathlib import Path


def main() -> None:
    root = Path(__file__).parent
    data_file = root / "data" / "india_space_pulse.json"
    data = json.loads(data_file.read_text(encoding="utf-8"))

    dist = root / "dist"
    (dist / "data").mkdir(parents=True, exist_ok=True)
    shutil.copy2(root / "index.html", dist / "index.html")
    shutil.copy2(data_file, dist / "data" / "india_space_pulse.json")
    if (root / "assets").exists():
        shutil.copytree(root / "assets", dist / "assets", dirs_exist_ok=True)

    sats = data["satellites"]
    leo = [s for s in sats if s["orbit_type"] == "LEO"]
    geo = [s for s in sats if s["orbit_type"] == "GEO"]
    pixxel = [s for s in sats if s["operator"] == "Pixxel"]
    upcoming = data["launches"]["upcoming"]

    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    brief = (
        f"# India Space Pulse — Verified Snapshot ({data['generated_utc']})\n\n"
        f"- **Tracked active spacecraft:** {len(sats)} ({len(leo)} LEO, {len(geo)} GEO)\n"
        f"- **Private EO tracked (Pixxel Firefly):** {len(pixxel)} satellites\n"
        f"- **Upcoming/manifested launches:** {len(upcoming)}\n\n"
        "## Draft Public Post (Edit in Your Own Words)\n"
        f"Built a small live tracker for India's active satellites and upcoming launches using raw CelesTrak OMM elements + Launch Library 2.\n"
        f"Right now it tracks {len(sats)} active Indian spacecraft ({len(pixxel)} private Pixxel Firefly + {len(sats) - len(pixxel)} ISRO) "
        f"and {len(upcoming)} upcoming manifested missions.\n"
        "Live link: <PASTE_YOUR_CLOUDFLARE_OR_GITHUB_PAGES_URL>\n"
    )
    (reports / "first_post_draft.md").write_text(brief, encoding="utf-8")
    print(f"Built {dist} and {reports / 'first_post_draft.md'}")


if __name__ == "__main__":
    main()
