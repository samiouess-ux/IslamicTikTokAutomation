"""Download only explicitly approved photo backgrounds for an isolated preview run."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.request import Request, urlopen

from PIL import Image

manifest_path = Path("data/background_photos_manifest.json")
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
approved = set(manifest.get("approved_photo_ids", []))
if not approved:
    raise SystemExit("No explicitly approved photo IDs; refusing preview download.")

downloaded = []
for item in manifest.get("candidates", []):
    if item.get("id") not in approved:
        continue
    url = item.get("image_url")
    relative = item.get("local_path")
    if not isinstance(url, str) or not url.startswith("https://"):
        continue
    if not isinstance(relative, str) or not relative.strip():
        continue
    target = Path(relative)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.is_file() or target.stat().st_size < 50_000:
        request = Request(url, headers={"User-Agent": "IslamicTikTokAutomation/1.0"})
        temporary = target.with_suffix(target.suffix + ".download")
        total = 0
        with urlopen(request, timeout=60) as response, temporary.open("wb") as output:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > 30 * 1024 * 1024:
                    raise SystemExit(f"Approved photo exceeds 30 MiB: {item['id']}")
                output.write(chunk)
        if total < 50_000:
            temporary.unlink(missing_ok=True)
            raise SystemExit(f"Approved photo download too small: {item['id']}")
        temporary.replace(target)
    try:
        with Image.open(target) as image:
            image.verify()
        with Image.open(target) as image:
            width, height = image.size
            if min(width, height) < 720:
                raise ValueError(f"Image dimensions below 720px: {width}x{height}")
    except Exception:
        target.unlink(missing_ok=True)
        raise
    downloaded.append(item["id"])

if not downloaded:
    raise SystemExit("No approved photo backgrounds were downloaded and verified.")
print(f"Downloaded and verified {len(downloaded)} explicitly approved photo backgrounds.")
