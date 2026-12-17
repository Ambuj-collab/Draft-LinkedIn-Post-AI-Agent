"""Research a topic on the web and draft a structured LinkedIn post.

PROVIDER=ollama (default, free, runs locally) or PROVIDER=anthropic (needs ANTHROPIC_API_KEY).
"""
import os

import requests

PROVIDER = os.getenv("PROVIDER", "ollama")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:14b")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")

SYSTEM = """You are a ghostwriter for a senior SDET (software development engineer in test) \
who posts on LinkedIn.

Rules:
- Base facts ONLY on the provided web research. Never invent statistics, quotes or links. \
If the research is thin, stay general and practical rather than making things up.
- Write in first person, simple plain English, short sentences, no buzzwords, minimal emojis.
- Structure the post exactly like this:
  1. Hook: one line that makes people stop scrolling.
  2. Context: 1-2 lines on why this matters to QA / test automation folks.
  3. Key points: 3-5 short bullets, each concrete and practical.
  4. Takeaway: one line of opinion or experience-based advice.
  5. Question: one question to invite comments.
  6. 3-5 relevant hashtags.
- Keep the post under 1300 characters.
- Output only the post text, nothing else."""


def search_web(topic: str, max_results: int = 8) -> list[dict]:
    """Free web search (DuckDuckGo, no API key)."""
    from ddgs import DDGS
    try:
        return list(DDGS().text(topic + " software testing", max_results=max_results))
    except Exception:
        return []


EDITOR = """You are a sharp editor of LinkedIn posts by a senior SDET. Rewrite the draft so it is better:
- Make the hook specific and punchy (no clichés like "In today's fast-paced world").
- Cut filler, hype and generic advice; keep concrete, practical points.
- Short sentences, plain words, first person, like a real engineer talking.
- Keep the exact structure (hook, context, 3-5 bullets, takeaway, question, hashtags) and stay under 1300 characters.
- Do not add any fact that is not in the draft.
Output only the improved post."""


def _llm_ollama(prompt: str, system: str = SYSTEM) -> str:
    try:
        r = requests.post(f"{OLLAMA_URL}/api/chat", timeout=300, json={
            "model": OLLAMA_MODEL, "stream": False,
            "options": {"temperature": 0.7},
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": prompt}]})
        r.raise_for_status()
    except requests.ConnectionError:
        raise RuntimeError("Ollama isn't running. Start it (open the Ollama app or `ollama serve`) "
                           f"and run `ollama pull {OLLAMA_MODEL}`.")
    return r.json()["message"]["content"].strip()


def _llm_anthropic(prompt: str) -> str:
    import anthropic
    resp = anthropic.Anthropic().messages.create(
        model=ANTHROPIC_MODEL, max_tokens=1500, system=SYSTEM,
        messages=[{"role": "user", "content": prompt}])
    return "".join(b.text for b in resp.content if b.type == "text").strip()


def draft_post(topic: str, tone: str = "practical and conversational",
               audience: str = "QA engineers and test automation folks",
               notes: str = "") -> dict:
    results = search_web(topic)
    research = "\n\n".join(f"[{i}] {r['title']}\n{r['body']}\n{r['href']}"
                           for i, r in enumerate(results, 1)) or "(no search results found)"
    prompt = (f"Topic: {topic}\nTone: {tone}\nAudience: {audience}\n"
              + (f"Author's own angle/experience (weave in): {notes}\n" if notes else "")
              + f"\nWeb research:\n{research}\n\nWrite the LinkedIn post now.")
    post = (_llm_anthropic if PROVIDER == "anthropic" else _llm_ollama)(prompt)
    if PROVIDER != "anthropic":  # second pass: self-edit for sharper writing
        edited = _llm_ollama(f"Draft to improve:\n\n{post}", EDITOR)
        if 200 < len(edited) <= 3000:
            post = edited
    return {"topic": topic, "post": post, "sources": [r["href"] for r in results[:5]]}
