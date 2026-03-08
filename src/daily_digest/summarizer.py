"""Summarize content via claude CLI (uses your existing subscription)."""

from __future__ import annotations

import os
import subprocess
import sys

SYSTEM_PROMPT = """\
你是一位專業的資訊整理者。你的任務是將影片或 Podcast 的逐字稿/描述，整理成一份詳細且忠於原文的繁體中文報告。

要求：
- 使用繁體中文
- 盡可能保留原文的細節、論述脈絡和具體內容
- 保留所有提到的具體數字、名稱、日期
- 按照內容的討論順序整理，用清楚的段落和小標題組織
- 不要過度精簡，寧可詳細也不要遺漏重要資訊
- 不要加入原文沒有的觀點或評論
"""

CROSS_ANALYSIS_PROMPT = """\
你是一位資深的財經與科技分析師。你會收到今天多個不同來源（Podcast、YouTube）的摘要報告。

請你綜合所有來源的內容，寫一份「今日綜合思考」：
- 找出不同來源之間的共同主題、互相印證或矛盾的觀點
- 串連不同來源的資訊，提煉出今天最值得關注的趨勢和訊號
- 如果有多個來源談到同一件事，比較他們的角度和看法差異
- 提出你的獨立思考：根據這些資訊，有什麼值得進一步關注或深入研究的方向
- 使用繁體中文，內容要有深度，不要流於表面
"""


def _log(msg: str):
    print(f"    [summarizer] {msg}", file=sys.stderr)


def _claude(prompt: str) -> str:
    """Call claude CLI with a prompt, return stdout."""
    cmd = ["claude", "-p", prompt, "--max-turns", "1"]
    _log(f"Calling claude CLI ({len(prompt)} chars prompt)...")
    env = {**os.environ}
    env.pop("CLAUDECODE", None)
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=300,
        env=env,
    )
    if result.returncode != 0:
        raise RuntimeError(f"claude CLI failed (rc={result.returncode}): {result.stderr[:500]}")
    return result.stdout.strip()


def test_connection() -> dict:
    """Test claude CLI connection. Returns {ok, base_url, error}."""
    base_url = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com (default)")
    try:
        reply = _claude("Reply with exactly one word: OK")
        return {"ok": True, "base_url": base_url, "reply": reply.strip()}
    except Exception as e:
        return {"ok": False, "base_url": base_url, "error": str(e)}


def summarize(item: dict) -> str:
    """Generate a detailed Traditional Chinese report for a content item."""
    content_parts = [f"標題：{item['title']}"]
    if item.get("description"):
        content_parts.append(f"描述：{item['description'][:3000]}")
    if item.get("transcript"):
        content_parts.append(f"字幕/逐字稿：\n{item['transcript'][:15000]}")
    if item.get("link"):
        content_parts.append(f"連結：{item['link']}")

    content_text = "\n\n".join(content_parts)
    prompt = f"{SYSTEM_PROMPT}\n\n請為以下內容產生詳細報告：\n\n{content_text}"
    return _claude(prompt)


def cross_analyze(summaries: list[dict]) -> str:
    """Generate a cross-content analysis from all summaries."""
    parts = []
    for s in summaries:
        parts.append(f"### {s['title']}（{s['source_name']}）\n\n{s['summary']}")

    all_content = "\n\n---\n\n".join(parts)
    prompt = f"{CROSS_ANALYSIS_PROMPT}\n\n以下是今天所有來源的摘要報告，請產生綜合思考：\n\n{all_content}"
    return _claude(prompt)
