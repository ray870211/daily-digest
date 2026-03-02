"""Summarize content using LLM API (Anthropic or Kimi)."""

from __future__ import annotations

import os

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

# Provider configs: {provider: (base_url, default_model, env_key)}
_PROVIDERS = {
    "anthropic": {
        "model": "claude-sonnet-4-20250514",
    },
    "kimi": {
        "base_url": "https://api.kimi.com/coding/v1",
        "model": "kimi-k2",
        "env_key": "KIMI_API_KEY",
    },
}


def _get_provider() -> str:
    return os.environ.get("LLM_PROVIDER", "anthropic").lower()


def _chat(system: str, user: str) -> str:
    """Send a chat completion request to the configured LLM provider."""
    provider = _get_provider()

    if provider == "anthropic":
        import anthropic
        client = anthropic.Anthropic()
        message = client.messages.create(
            model=_PROVIDERS["anthropic"]["model"],
            max_tokens=4096,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return message.content[0].text

    # OpenAI-compatible providers (kimi, etc.)
    cfg = _PROVIDERS.get(provider)
    if not cfg:
        raise ValueError(f"Unknown LLM_PROVIDER: {provider}")

    from openai import OpenAI
    client = OpenAI(
        api_key=os.environ[cfg["env_key"]],
        base_url=cfg["base_url"],
    )
    response = client.chat.completions.create(
        model=cfg["model"],
        max_tokens=4096,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    return response.choices[0].message.content


def test_connection() -> dict:
    """Test LLM connection. Returns {ok, provider, model, error}."""
    provider = _get_provider()
    cfg = _PROVIDERS.get(provider, {})
    model = cfg.get("model", "unknown")
    try:
        reply = _chat("You are a test assistant.", "Reply with exactly: OK")
        return {"ok": True, "provider": provider, "model": model, "reply": reply.strip()}
    except Exception as e:
        return {"ok": False, "provider": provider, "model": model, "error": str(e)}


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
    return _chat(SYSTEM_PROMPT, f"請為以下內容產生詳細報告：\n\n{content_text}")


def cross_analyze(summaries: list[dict]) -> str:
    """Generate a cross-content analysis from all summaries."""
    parts = []
    for s in summaries:
        parts.append(f"### {s['title']}（{s['source_name']}）\n\n{s['summary']}")

    all_content = "\n\n---\n\n".join(parts)
    return _chat(CROSS_ANALYSIS_PROMPT, f"以下是今天所有來源的摘要報告，請產生綜合思考：\n\n{all_content}")
