"""Build a static Nuvio/Stremio catalog addon from an exported IMDb Watchlist CSV."""

from __future__ import annotations

import concurrent.futures
import csv
import json
from pathlib import Path
import urllib.error
import urllib.request

CSV_PATH = Path(r"c:\Users\Karisan\Downloads\86c371e9-c640-4b08-84b8-423d5af2bf5b.csv")
PROJECT_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = PROJECT_DIR / "manifest.json"
CATALOG_PATH = PROJECT_DIR / "catalog" / "movie" / "imdb-watchlist.json"

CINEMETA_URL = "https://v3-cinemeta.strem.io/meta/movie/{imdb_id}.json"
METAHUB_POSTER = "https://images.metahub.space/poster/medium/{imdb_id}/img"
METAHUB_BACKGROUND = "https://images.metahub.space/background/medium/{imdb_id}/img"
USER_AGENT = "Mozilla/5.0"
REQUEST_TIMEOUT_SECONDS = 8


def upgrade_metahub_poster(url: str) -> str:
    """Upgrade small Metahub poster URLs to medium for sharper TV display."""
    if url.startswith("https://images.metahub.space/poster/small/"):
        return url.replace("/poster/small/", "/poster/medium/", 1)
    return url


def ensure_https_url(url: str | None, fallback: str) -> str:
    """Return an absolute https:// URL, normalizing http:// or using fallback."""
    if not url or not isinstance(url, str):
        return fallback
    cleaned = url.strip()
    if cleaned.startswith("https://"):
        return upgrade_metahub_poster(cleaned)
    if cleaned.startswith("http://"):
        return upgrade_metahub_poster("https://" + cleaned[len("http://") :])
    return fallback


def parse_csv_movies(csv_path: Path) -> list[dict[str, str]]:
    """Read IMDb CSV and return movie rows sorted by Position ascending."""
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        movies = [
            row
            for row in reader
            if (row.get("Title Type") or "").strip().lower() == "movie"
        ]

    movies.sort(key=lambda r: int((r.get("Position") or "0").strip() or 0))
    return movies


def fetch_cinemeta(imdb_id: str) -> dict | None:
    """Fetch movie metadata from Cinemeta, returning None on any error."""
    req = urllib.request.Request(
        CINEMETA_URL.format(imdb_id=imdb_id),
        headers={"User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
            if resp.status != 200:
                return None
            payload = json.loads(resp.read().decode("utf-8"))
            meta = payload.get("meta")
            return meta if isinstance(meta, dict) else None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
        return None


def split_csv_list(raw: str | None) -> list[str]:
    """Split comma-separated CSV fields into stripped non-empty strings."""
    if not raw:
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def build_meta_entry(row: dict[str, str], cm: dict | None) -> dict:
    """Merge CSV row with optional Cinemeta metadata into a Stremio/Nuvio meta object."""
    imdb_id = (row.get("Const") or "").strip()
    title = (cm.get("name") if cm else None) or (row.get("Title") or "").strip()
    year = (row.get("Year") or "").strip()
    release_info = (cm.get("releaseInfo") if cm else None) or year

    poster_fallback = METAHUB_POSTER.format(imdb_id=imdb_id)
    bg_fallback = METAHUB_BACKGROUND.format(imdb_id=imdb_id)

    poster = ensure_https_url(cm.get("poster") if cm else None, poster_fallback)
    background = ensure_https_url(cm.get("background") if cm else None, bg_fallback)

    meta: dict = {
        "id": imdb_id,
        "type": "movie",
        "name": title,
        "poster": poster,
        "background": background,
    }

    if cm and isinstance(cm.get("logo"), str) and cm["logo"].strip().startswith("http"):
        meta["logo"] = ensure_https_url(cm["logo"], "")
        if not meta["logo"]:
            meta.pop("logo")

    description = ""
    if cm and isinstance(cm.get("description"), str):
        description = cm["description"].strip()
    if not description:
        description = (row.get("Description") or "").strip()
    if description:
        meta["description"] = description

    if release_info:
        meta["releaseInfo"] = str(release_info).strip()

    imdb_rating = (cm.get("imdbRating") if cm else None) or (row.get("IMDb Rating") or "").strip()
    if imdb_rating:
        meta["imdbRating"] = str(imdb_rating).strip()

    genres = (cm.get("genres") if cm else None) or split_csv_list(row.get("Genres"))
    if genres:
        meta["genres"] = genres

    directors = (cm.get("director") if cm else None) or split_csv_list(row.get("Directors"))
    if directors:
        meta["director"] = directors

    runtime = cm.get("runtime") if cm else None
    if not runtime and (row.get("Runtime (mins)") or "").strip():
        runtime = f"{row['Runtime (mins)'].strip()} min"
    if runtime:
        meta["runtime"] = str(runtime).strip()

    return meta


def main() -> None:
    rows = parse_csv_movies(CSV_PATH)
    imdb_ids = [(r.get("Const") or "").strip() for r in rows]

    cinemeta_results: dict[str, dict | None] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        future_map = {executor.submit(fetch_cinemeta, iid): iid for iid in imdb_ids}
        for future in concurrent.futures.as_completed(future_map):
            iid = future_map[future]
            cinemeta_results[iid] = future.result()

    metas: list[dict] = []
    cm_hits = 0
    fallbacks = 0
    missing_descriptions: list[str] = []

    for row in rows:
        iid = (row.get("Const") or "").strip()
        cm = cinemeta_results.get(iid)
        if cm:
            cm_hits += 1
        else:
            fallbacks += 1
        entry = build_meta_entry(row, cm)
        if not entry.get("description"):
            missing_descriptions.append(f"{iid} ({entry['name']})")
        metas.append(entry)

    manifest = {
        "id": "com.niklas.nuvio.imdbwatchlist",
        "version": "1.0.0",
        "name": "IMDB watchlist",
        "description": f"Statisk IMDb Watchlist med {len(metas)} film",
        "resources": ["catalog"],
        "types": ["movie"],
        "idPrefixes": ["tt"],
        "catalogs": [
            {
                "type": "movie",
                "id": "imdb-watchlist",
                "name": "IMDB watchlist",
            }
        ],
        "behaviorHints": {
            "configurable": False,
            "adult": False,
            "p2p": False,
        },
    }

    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CATALOG_PATH.write_text(
        json.dumps({"metas": metas}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"Total movies: {len(metas)}")
    print(f"Cinemeta hits: {cm_hits}, Fallbacks: {fallbacks}")
    print(f"Missing descriptions: {len(missing_descriptions)}")
    if missing_descriptions:
        print("Titles missing description:", ", ".join(missing_descriptions))


if __name__ == "__main__":
    main()
