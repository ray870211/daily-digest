"""Fetch YouTube channel videos and transcripts via yt-dlp."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path


def _log(msg: str):
    print(f"    [youtube] {msg}", file=sys.stderr)


def fetch_videos(source: dict) -> list[dict]:
    """Return latest videos from a YouTube channel.

    Each item: {key, title, description, link, transcript, source_name, type}
    """
    channel_id = source["id"]
    url = f"https://www.youtube.com/{channel_id}"
    is_livestream = source.get("filter") == "livestream"

    if is_livestream:
        url += "/streams"

    # List recent videos (up to 5)
    cmd = [
        "yt-dlp",
        "--flat-playlist",
        "--playlist-end", "5",
        "--dump-json",
        "--no-warnings",
        url,
    ]
    _log(f"Listing videos: {url}")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        _log(f"Error listing videos: {e}")
        return []

    if result.returncode != 0:
        _log(f"yt-dlp list failed (rc={result.returncode}): {result.stderr[:500]}")
        return []

    entries = []
    for line in result.stdout.strip().split("\n"):
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue

    results = []
    limit = source.get("limit", 1)
    for entry in entries[:limit]:
        video_id = entry.get("id", "")
        title = entry.get("title", "")
        # Always construct canonical URL from video_id
        video_url = f"https://www.youtube.com/watch?v={video_id}"
        key = f"youtube:{channel_id}:{video_id}"

        item = {
            "key": key,
            "title": title,
            "description": entry.get("description", ""),
            "link": video_url,
            "transcript": "",
            "source_name": channel_id,
            "type": "youtube",
        }

        # Try to get transcript if requested
        if source.get("transcript"):
            _log(f"Fetching subtitles for: {title} ({video_url})")
            item["transcript"] = _get_transcript(video_url)
            _log(f"Subtitle length: {len(item['transcript'])} chars")

            # Fallback to audio transcription if no subtitles
            if not item["transcript"]:
                _log(f"No subtitles, falling back to audio transcription...")
                try:
                    from daily_digest.transcriber import transcribe_video
                    item["transcript"] = transcribe_video(video_url)
                    _log(f"Audio transcription length: {len(item['transcript'])} chars")
                except Exception as e:
                    _log(f"Audio transcription failed: {e}")

        results.append(item)

    return results


def _get_transcript(video_url: str) -> str:
    """Download subtitles for a video, return as text."""
    with tempfile.TemporaryDirectory() as tmpdir:
        out_template = str(Path(tmpdir) / "sub")
        cmd = [
            "yt-dlp",
            "--write-subs",
            "--write-auto-subs",
            "--sub-langs", "zh-TW,zh-Hant,zh-Hans,zh,en",
            "--sub-format", "vtt",
            "--skip-download",
            "-o", out_template,
            video_url,
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            _log(f"Transcript download error: {e}")
            return ""

        if result.returncode != 0:
            _log(f"Transcript download failed (rc={result.returncode}): {result.stderr[:500]}")

        # Log what files were created
        files = list(Path(tmpdir).iterdir())
        _log(f"Files in tmpdir: {[f.name for f in files]}")

        # Find any subtitle file
        for f in sorted(Path(tmpdir).glob("sub*")):
            if not f.is_file():
                continue
            _log(f"Reading subtitle file: {f.name} ({f.stat().st_size} bytes)")
            text = f.read_text(encoding="utf-8", errors="replace")
            # Strip VTT headers and timestamps, keep text lines
            lines = []
            for line in text.split("\n"):
                line = line.strip()
                if not line or line.startswith("WEBVTT") or "-->" in line or line.isdigit():
                    continue
                if line.startswith("NOTE") or line.startswith("Kind:") or line.startswith("Language:"):
                    continue
                # Remove HTML tags like <c> </c>
                import re
                line = re.sub(r"<[^>]+>", "", line)
                # Remove duplicate consecutive lines
                if not lines or line != lines[-1]:
                    lines.append(line)
            if lines:
                return "\n".join(lines)
    return ""
