"""CLI entry point for daily-digest."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

import click


def _load_dotenv(config_dir: Path | None = None):
    """Load .env from config_dir parent or cwd."""
    candidates = [Path.cwd() / ".env"]
    if config_dir:
        candidates.insert(0, config_dir.parent / ".env")
    for env_path in candidates:
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip())
            break

from daily_digest.config import load_sources, load_webhook
from daily_digest.fetchers.podcast import fetch_episodes
from daily_digest.fetchers.youtube import fetch_videos
from daily_digest.notifier import send_discord
from daily_digest.state import DigestState
from daily_digest.summarizer import cross_analyze, summarize, test_connection


@click.group()
def main():
    """Daily digest — fetch, summarize, and push to Discord."""


@main.command()
@click.option("--config-dir", type=click.Path(exists=True, path_type=Path), default="config")
def test(config_dir: Path):
    """Test LLM and Discord connections."""
    _load_dotenv(config_dir)

    # Test LLM
    click.echo("[1/2] Testing LLM connection...")
    result = test_connection()
    if result["ok"]:
        click.echo(f"  OK — provider: {result['provider']}, model: {result['model']}")
    else:
        click.echo(f"  FAILED — provider: {result['provider']}, model: {result['model']}")
        click.echo(f"  Error: {result['error']}")
        raise SystemExit(1)

    # Test Discord webhook
    click.echo("[2/2] Testing Discord webhook...")
    config_dir = config_dir.resolve() if not config_dir.is_absolute() else config_dir
    try:
        webhook_url = load_webhook(config_dir)
        if not webhook_url:
            click.echo("  FAILED — discord-webhook.txt is empty")
            raise SystemExit(1)
        click.echo(f"  OK — webhook configured")
    except FileNotFoundError:
        click.echo("  FAILED — config/discord-webhook.txt not found")
        raise SystemExit(1)

    click.echo("\nAll checks passed!")


def _preflight(config_dir: Path):
    """Run preflight checks before the main pipeline."""
    click.echo("=== Preflight checks ===")
    click.echo("[1/3] Loading .env...")
    _load_dotenv(config_dir)
    click.echo("  OK")

    click.echo("[2/3] Testing LLM connection...")
    result = test_connection()
    if result["ok"]:
        click.echo(f"  OK — {result['provider']} / {result['model']}")
    else:
        click.echo(f"  FAILED — {result['error']}")
        raise SystemExit(1)

    click.echo("[3/3] Loading sources...")
    sources = load_sources(config_dir.resolve() if not config_dir.is_absolute() else config_dir)
    click.echo(f"  OK — {len(sources)} sources")
    click.echo("========================\n")


@main.command()
@click.option("--dry-run", is_flag=True, help="Fetch and summarize but don't push to Discord.")
@click.option("--config-dir", type=click.Path(exists=True, path_type=Path), default="config")
@click.option("--output-dir", type=click.Path(path_type=Path), default="summaries")
@click.option("--skip-check", is_flag=True, help="Skip preflight checks.")
def run(dry_run: bool, config_dir: Path, output_dir: Path, skip_check: bool):
    """Run the daily digest pipeline."""
    if not skip_check:
        _preflight(config_dir)
    else:
        _load_dotenv(config_dir)
    config_dir = config_dir.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    transcripts_dir = output_dir / "transcripts"
    transcripts_dir.mkdir(parents=True, exist_ok=True)

    sources = load_sources(config_dir)
    state = DigestState(config_dir)

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    md_path = output_dir / f"{today}.md"

    new_items: list[dict] = []
    summaries: list[str] = []
    discord_lines: list[str] = [f"📰 **每日摘要 {today}**\n"]

    for source in sources:
        source_type = source.get("type", "")
        source_name = source.get("name") or source.get("id", "unknown")
        click.echo(f"Processing: {source_name} ({source_type})")

        try:
            if source_type == "podcast":
                items = fetch_episodes(source)
            elif source_type == "youtube-channel":
                items = fetch_videos(source)
            else:
                click.echo(f"  Unknown type: {source_type}, skipping")
                continue
        except Exception as e:
            click.echo(f"  Error fetching {source_name}: {e}")
            continue

        click.echo(f"  Fetched {len(items)} items")
        for item in items:
            if state.is_processed(item["key"]):
                click.echo(f"  Skip (already processed): {item['title']}")
                continue

            desc_len = len(item.get("description") or "")
            transcript_len = len(item.get("transcript") or "")
            click.echo(f"  Summarizing: {item['title']}")
            click.echo(f"    description: {desc_len} chars, transcript: {transcript_len} chars")
            try:
                summary = summarize(item)
            except Exception as e:
                click.echo(f"  Error summarizing: {e}")
                continue

            # Save transcript/description raw text
            raw_text = item.get("transcript") or item.get("description") or ""
            if raw_text:
                safe_name = "".join(c if c.isalnum() or c in "-_ " else "_" for c in item["title"])[:80].strip()
                transcript_path = transcripts_dir / f"{today}_{safe_name}.txt"
                transcript_path.write_text(raw_text, encoding="utf-8")
                click.echo(f"    Saved transcript: {transcript_path.name}")

            new_items.append(item)
            md_block = f"## {item['title']}\n\n**來源：** {source_name}\n**連結：** {item.get('link', 'N/A')}\n\n{summary}\n"
            summaries.append(md_block)

            # One-line for Discord
            first_line = summary.split("\n")[0][:200]
            discord_lines.append(f"**{item['title']}** ({source_name})\n{first_line}\n")

            state.mark_processed(item["key"], item["title"])

    if not new_items:
        click.echo("No new content found.")
        return

    # Cross-content analysis
    click.echo("Generating cross-content analysis...")
    analysis = ""
    try:
        analysis_input = [
            {"title": item["title"], "source_name": item.get("source_name", ""), "summary": s}
            for item, s in zip(new_items, [md.split("\n\n", 3)[-1] for md in summaries])
        ]
        analysis = cross_analyze(analysis_input)
    except Exception as e:
        click.echo(f"  Error generating analysis: {e}")

    # Write markdown
    header = f"# 每日摘要 {today}\n\n"
    body = "\n---\n\n".join(summaries)
    if analysis:
        body += "\n---\n\n## 📊 今日綜合思考\n\n" + analysis + "\n"
    content = header + body
    if md_path.exists():
        content = "\n\n---\n\n" + body
        with open(md_path, "a", encoding="utf-8") as f:
            f.write(content)
    else:
        md_path.write_text(content, encoding="utf-8")
    click.echo(f"Written to {md_path}")

    # Discord
    if dry_run:
        click.echo("Dry run — skipping Discord notification.")
        click.echo("\n".join(discord_lines))
    else:
        try:
            webhook_url = load_webhook(config_dir)
            discord_text = "\n".join(discord_lines)
            send_discord(webhook_url, discord_text)
            click.echo("Discord notification sent.")
        except Exception as e:
            click.echo(f"Error sending Discord notification: {e}")
