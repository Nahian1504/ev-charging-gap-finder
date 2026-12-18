import io
import os
import zipfile
from pathlib import Path

import requests

from . import config

TIMEOUT = 300


def api_key(env_file: Path = config.ROOT / ".env") -> str:
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            value = value.strip().strip("\"'")
            if name.strip() == "AFDC_API_KEY" and value:
                return value
    return os.environ.get("AFDC_API_KEY") or "DEMO_KEY"


def _get(url: str, params: dict | None = None) -> bytes:
    host = url.split("/")[2]
    try:
        response = requests.get(url, params=params, timeout=TIMEOUT)
    except requests.RequestException as exc:
        raise RuntimeError(f"Could not reach {host} ({type(exc).__name__}).") from None
    if response.status_code != 200:
        hint = ""
        if response.status_code in (403, 429):
            hint = " Check the API key or wait an hour for the rate limit to reset."
        raise RuntimeError(f"{host} answered with HTTP {response.status_code}.{hint}")
    return response.content


def download_all(raw_dir: Path = config.RAW_DIR, force: bool = False) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)

    def needed(name: str) -> bool:
        path = raw_dir / name
        if path.exists() and not force:
            print(f"  {name}: already downloaded (use --force to refresh)")
            return False
        print(f"  {name}: downloading ...")
        return True

    if needed(config.EV_FILE):
        params = {"$select": config.EV_FIELDS, "$limit": 5_000_000}
        (raw_dir / config.EV_FILE).write_bytes(_get(config.EV_URL, params))

    if needed(config.STATION_FILE):
        params = {
            "api_key": api_key(),
            "fuel_type": "ELEC",
            "state": config.STATE,
            "limit": "all",
        }
        (raw_dir / config.STATION_FILE).write_bytes(_get(config.STATION_URL, params))

    if needed(config.ZIP_FILE):
        with zipfile.ZipFile(io.BytesIO(_get(config.ZIP_URL))) as archive:
            member = next(n for n in archive.namelist() if n.endswith(".txt"))
            (raw_dir / config.ZIP_FILE).write_bytes(archive.read(member))
