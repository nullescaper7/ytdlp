import json
import os
import re
import subprocess
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse

app = FastAPI(title="ytmusicauto-extractor")

RESOLVER_TOKEN = os.getenv("RESOLVER_TOKEN", "").strip()
YTDLP_TIMEOUT_SECONDS = int(os.getenv("YTDLP_TIMEOUT_SECONDS", "30"))

VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")


def require_token(x_resolver_token: Optional[str]) -> None:
    if not RESOLVER_TOKEN:
        return
    if (x_resolver_token or "").strip() != RESOLVER_TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized")


def score_format(fmt: Dict[str, Any]) -> tuple[int, float]:
    vcodec = str(fmt.get("vcodec") or "")
    acodec = str(fmt.get("acodec") or "")
    ext = str(fmt.get("ext") or "").lower()

    # Audio-only preferred.
    is_audio_only = 1 if vcodec == "none" and acodec not in ("none", "") else 0
    # Prefer m4a over webm/others.
    ext_priority = 2 if ext == "m4a" else 1 if ext == "webm" else 0
    abr = float(fmt.get("abr") or fmt.get("tbr") or 0.0)
    return (is_audio_only * 100 + ext_priority, abr)


def pick_best_url(formats: List[Dict[str, Any]]) -> Optional[str]:
    candidates: List[Dict[str, Any]] = []
    for fmt in formats:
        url = str(fmt.get("url") or "").strip()
        if not url:
            continue
        candidates.append(fmt)
    if not candidates:
        return None

    candidates.sort(key=score_format, reverse=True)
    return str(candidates[0].get("url") or "").strip() or None


@app.get("/")
def health() -> Dict[str, str]:
    return {"ok": "true", "service": "ytmusicauto-extractor"}


@app.get("/resolve/{video_id}")
def resolve(video_id: str, x_resolver_token: Optional[str] = Header(default=None)) -> JSONResponse:
    require_token(x_resolver_token)

    if not VIDEO_ID_RE.match(video_id):
        return JSONResponse({"error": "Invalid videoId"}, status_code=400)

    cmd = [
        "yt-dlp",
        "-J",
        "--no-playlist",
        f"https://www.youtube.com/watch?v={video_id}",
    ]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=YTDLP_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return JSONResponse({"error": "yt-dlp timeout"}, status_code=504)
    except Exception as exc:  # pragma: no cover
        return JSONResponse({"error": f"yt-dlp execution failed: {exc}"}, status_code=500)

    if proc.returncode != 0:
        stderr = (proc.stderr or "").strip()
        return JSONResponse(
            {"error": f"yt-dlp failed", "details": stderr[:400]},
            status_code=502,
        )

    try:
        payload = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return JSONResponse({"error": "Invalid yt-dlp JSON output"}, status_code=502)

    formats = payload.get("formats") or []
    if not isinstance(formats, list):
        return JSONResponse({"error": "Missing formats in yt-dlp response"}, status_code=502)

    url = pick_best_url(formats)
    if not url:
        return JSONResponse({"error": "No playable stream URL found"}, status_code=502)

    return JSONResponse({"url": url, "source": "yt-dlp"})
