"""Research ANY topic on the web and draft a structured LinkedIn post.

PROVIDER=ollama (default, free, runs locally) or PROVIDER=anthropic (needs ANTHROPIC_API_KEY).
"""
import ipaddress
import os
import socket
import time
from urllib.parse import urlparse

import requests

PROVIDER = os.getenv("PROVIDER", "ollama")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:14b")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")
AUTHOR = os.getenv("AUTHOR_BIO", "a senior software test engineer (SDET)")
SEARCH_RESULTS = int(os.getenv("SEARCH_RESULTS", "8"))   # results searched
READ_PAGES = int(os.getenv("READ_PAGES", "3"))            # pages read in full
PAGE_CHARS = 3500                                          # text kept per page

SYSTEM = f"""You are a ghostwriter for {AUTHOR} who posts on LinkedIn. \
The topic can be anything; adapt vocabulary and examples to the topic and audience given.

Rules:
- Base facts ONLY on the provided web research. Never invent statistics, quotes or links. \
If the research is thin, stay general rather than making things up.
- Write in first person, simple plain English, short sentences, no buzzwords, minimal emojis.
- Structure the post exactly like this:
  1. Hook: one line that makes people stop scrolling.
  2. Context: 1-2 lines on why this matters to the audience.
  3. Key points: 3-5 short bullets, each concrete and specific (use real details from the research).
  4. Takeaway: one line of opinion or experience-based advice.
  5. Question: one question to invite comments.
  6. 3-5 relevant hashtags.
- Keep the post under 1300 characters.
- Output only the post text, nothing else."""

EDITOR = """You are a sharp editor of LinkedIn posts. Rewrite the draft so it is better:
- Make the hook specific and punchy (no clichés like "In today's fast-paced world").
- Cut filler, hype and generic advice; keep concrete, specific points.
- Short sentences, plain words, first person, like a real person talking.
- Keep the exact structure (hook, context, 3-5 bullets, takeaway, question, hashtags) and stay under 1300 characters.
- Do not add any fact that is not in the draft.
Output only the improved post."""


def search_web(topic: str) -> list[dict]:
    """Free web search (DuckDuckGo, no API key). Searches the topic as given."""
    from ddgs import DDGS
    # "auto" often returns relative redirect links (/go/v1/...), so prefer backends
    # that give real URLs and drop anything that isn't an absolute http(s) link.
    # Backends are flaky (any can return nothing or redirect links), so try several, twice.
    for attempt in range(2):
        for backend in ("auto", "yahoo", "bing", "brave", "duckduckgo"):
            try:
                found = DDGS().text(topic, max_results=SEARCH_RESULTS, backend=backend)
            except Exception:
                continue
            good = [r for r in found if str(r.get("href", "")).startswith(("http://", "https://"))]
            if good:
                return good
        time.sleep(1.5)
    return []


def _is_public_http(url: str) -> bool:
    """Only fetch public http(s) URLs (never localhost/private networks)."""
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    try:
        for info in socket.getaddrinfo(p.hostname, None):
            if not ipaddress.ip_address(info[4][0]).is_global:
                return False
    except Exception:
        return False
    return True


def fetch_page_text(url: str) -> str:
    """Download a page and return its readable text (best effort, size-limited)."""
    if not _is_public_http(url):
        return ""
    try:
        r = requests.get(url, timeout=8, stream=True, allow_redirects=False,
                         headers={"User-Agent": "Mozilla/5.0 (research-bot)"})
        if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
            return ""
        html = r.raw.read(400_000, decode_content=True)
        import lxml.html
        doc = lxml.html.fromstring(html)
        for bad in doc.xpath("//script|//style|//nav|//footer|//header|//aside|//form"):
            bad.drop_tree()
        text = " ".join(doc.text_content().split())
        return text[:PAGE_CHARS]
    except Exception:
        return ""


def _llm_ollama(prompt: str, system: str = SYSTEM) -> str:
    try:
        r = requests.post(f"{OLLAMA_URL}/api/chat", timeout=300, json={
            "model": OLLAMA_MODEL, "stream": False,
            "options": {"temperature": 0.7, "num_ctx": 8192},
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
               audience: str = "professionals on LinkedIn interested in this topic",
               notes: str = "") -> dict:
    results = search_web(topic)

    blocks = []
    for i, r in enumerate(results, 1):
        body = fetch_page_text(r["href"]) if i <= READ_PAGES else ""
        blocks.append(f"[{i}] {r['title']}\nURL: {r['href']}\nSummary: {r['body']}"
                      + (f"\nPage text: {body}" if body else ""))
    research = "\n\n".join(blocks) or "(no search results found)"

    prompt = (f"Topic: {topic}\nTone: {tone}\nAudience: {audience}\n"
              + (f"Author's own angle/experience (weave in): {notes}\n" if notes else "")
              + f"\nWeb research:\n{research}\n\nWrite the LinkedIn post now.")
    post = (_llm_anthropic if PROVIDER == "anthropic" else _llm_ollama)(prompt)
    if PROVIDER != "anthropic":  # second pass: self-edit for sharper writing
        edited = _llm_ollama(f"Draft to improve:\n\n{post}", EDITOR)
        if 200 < len(edited) <= 3000:
            post = edited
    return {"topic": topic, "post": post, "sources": [r["href"] for r in results]}
