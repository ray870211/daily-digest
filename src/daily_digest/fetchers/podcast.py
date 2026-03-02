"""Fetch podcast episodes via RSS and transcribe audio."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

import feedparser


def _log(msg: str):
    print(f"    [podcast] {msg}", file=sys.stderr)


def fetch_episodes(source: dict) -> list[dict]:
    """Return latest episodes from an RSS feed.

    Each item: {key, title, description, link, transcript}
    """
    feed = feedparser.parse(source["feed"])
    limit = source.get("limit", 1)
    results = []
    for entry in feed.entries[:limit]:
        key = f"podcast:{source['name']}:{entry.get('id', entry.get('link', entry.get('title')))}"

        # Find audio URL from enclosures
        audio_url = ""
        for enc in entry.get("enclosures", []):
            if enc.get("type", "").startswith("audio/"):
                audio_url = enc.get("href", "")
                break
        if not audio_url:
            # Try links
            for link in entry.get("links", []):
                if link.get("type", "").startswith("audio/"):
                    audio_url = link.get("href", "")
                    break

        transcript = ""
        if audio_url:
            _log(f"Downloading audio: {audio_url[:100]}...")
            transcript = _download_and_transcribe(audio_url)
            _log(f"Transcript length: {len(transcript)} chars")
        else:
            _log("No audio URL found in RSS entry")

        results.append({
            "key": key,
            "title": entry.get("title", ""),
            "description": entry.get("summary", entry.get("description", "")),
            "link": entry.get("link", ""),
            "transcript": transcript,
            "source_name": source["name"],
            "type": "podcast",
        })
    return results


def _download_and_transcribe(audio_url: str) -> str:
    """Download podcast audio and transcribe with faster-whisper."""
    with tempfile.TemporaryDirectory() as tmpdir:
        audio_path = Path(tmpdir) / "episode.m4a"

        # Download with curl (podcast audio is direct URL, no need for yt-dlp)
        cmd = ["curl", "-sL", "-o", str(audio_path), audio_url]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            _log(f"Download error: {e}")
            return ""

        if result.returncode != 0 or not audio_path.exists():
            _log(f"Download failed (rc={result.returncode})")
            return ""

        size_mb = audio_path.stat().st_size / (1024 * 1024)
        _log(f"Audio file: {size_mb:.1f} MB")

        from daily_digest.transcriber import transcribe_audio
        return transcribe_audio(str(audio_path))
