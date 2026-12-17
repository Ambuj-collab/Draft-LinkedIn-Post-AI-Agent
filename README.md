# LinkedIn Post Drafting Agent

Give it a topic. The agent searches the web, then drafts a structured LinkedIn post
(hook, context, key points, takeaway, question, hashtags) with source links.
It runs locally and is free by default: a local LLM (Ollama) plus DuckDuckGo search.
You review and edit the draft, then post it yourself.

## How it works

```
topic + your angle -> web search (DuckDuckGo) -> local LLM draft -> LLM edit pass -> you review -> post
```

## Prerequisites

| Requirement | Details |
|---|---|
| macOS / Linux / Windows | Examples below use macOS/zsh |
| Python 3.10+ | Check with `python3 --version` |
| Ollama | Free local LLM runner, https://ollama.com/download |
| RAM | 16 GB+ recommended for the default 14B model (about 9 GB download). On 8-12 GB RAM use `llama3.1:8b` instead (about 5 GB) |
| Disk space | About 10 GB free for the model |
| Internet | For web search and the one-time model download |
| LinkedIn account | You must be signed in in your browser to post |

No API keys are needed for the default setup.

Optional extras:
- **Claude instead of Ollama:** an Anthropic API key (`PROVIDER=anthropic`).
- **Automatic publishing:** a LinkedIn developer app (see "Publish via API" below).

## Setup (one time)

1. **Install Ollama.** Download the app from https://ollama.com/download, open it once.
   Or with Homebrew: `brew install ollama`.
   If `ollama` isn't found in the terminal, the binary on macOS is at
   `/Applications/Ollama.app/Contents/Resources/ollama`. Add it to your PATH:
   ```bash
   echo 'export PATH="$PATH:/Applications/Ollama.app/Contents/Resources"' >> ~/.zshrc && source ~/.zshrc
   ```
2. **Download the model** (about 9 GB, takes a few minutes):
   ```bash
   ollama pull qwen2.5:14b
   ollama list        # should show qwen2.5:14b
   ```
3. **Create the Python environment and install dependencies:**
   ```bash
   cd /path/to/Linkedin_posts_app
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

## Run the web UI

Every time you want to use the app:

1. Make sure the Ollama app is running (menu bar icon), or run `ollama serve`.
2. In a terminal, from the project folder:
   ```bash
   source .venv/bin/activate
   python web.py
   ```
3. Open http://127.0.0.1:5000 in your browser.
4. Enter a topic (be specific), and optionally your own angle or experience.
   Click **Research & draft**. The first draft takes 1-3 minutes while the model loads.
5. Edit the draft in the text box and check the sources.
6. Click **Copy & open LinkedIn**, paste (Cmd+V) into the LinkedIn post box, review, and click **Post**.

Keep the terminal tab open while you use the app; closing it stops the server.
Stop the server with Ctrl+C. After every restart, reload the browser page (Cmd+Shift+R).

## Run from the command line

```bash
python cli.py draft "Flaky tests in Playwright" --notes "we cut flakiness 40% with trace-based triage"
```
Drafts are saved in `drafts/` as Markdown. Options: `--tone`, `--audience`, `--notes`.

## Configuration (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `PROVIDER` | `ollama` | `ollama` (free, local) or `anthropic` |
| `OLLAMA_MODEL` | `qwen2.5:14b` | Any model you have pulled, e.g. `llama3.1:8b`, `gemma3:12b` |
| `OLLAMA_URL` | `http://localhost:11434` | Ollama server address |
| `AUTHOR_BIO` | `a senior software test engineer (SDET)` | Who the post is written as. Change it for non-testing topics, e.g. `a product manager` |
| `SEARCH_RESULTS` | `8` | Web results searched |
| `READ_PAGES` | `3` | Top results whose full page text is read (the rest use snippets) |
| `ANTHROPIC_API_KEY` | none | Only for `PROVIDER=anthropic` |
| `ANTHROPIC_MODEL` | `claude-sonnet-5-5` | Only for `PROVIDER=anthropic` |

Example for a smaller machine: `export OLLAMA_MODEL=llama3.1:8b` before `python web.py`.

## Publish via API (optional, advanced)

The "Copy & open LinkedIn" button needs no setup. To publish directly from the app instead:

1. Create an app at https://www.linkedin.com/developers/apps. It must be linked to a LinkedIn
   Company Page (a personal placeholder page works). This link can't be undone.
2. In the app's **Products** tab, request **Share on LinkedIn** and
   **Sign In with LinkedIn using OpenID Connect**.
3. In the **Auth** tab, add the redirect URL `http://localhost:8765/callback` and copy the
   Client ID and Client Secret.
4. Connect once:
   ```bash
   export LINKEDIN_CLIENT_ID=your_id LINKEDIN_CLIENT_SECRET=your_secret
   python cli.py auth
   ```
5. Publish with `python cli.py publish drafts/<file>.md` (asks y/N) or the
   **Publish via API** button in the UI.

Without this setup, the Publish via API button returns an error. That is expected.
Tokens are stored in `.linkedin_token.json` and expire in about 60 days; re-run `auth`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Failed to fetch` in the page | The web server stopped. Restart `python web.py` and reload the page |
| `forbidden` error | The page is from before a restart. Hard-reload (Cmd+Shift+R) |
| `Ollama isn't running` | Open the Ollama app or run `ollama serve` |
| `ollama: command not found` | Add the Ollama binary to PATH (Setup step 1) |
| `pip: command not found` | Activate the venv: `source .venv/bin/activate` |
| Very slow drafts or system lag | Use a smaller model: `export OLLAMA_MODEL=llama3.1:8b` |
| Port 5000 busy | Change `port=5000` at the bottom of `web.py` |
| Generic or inaccurate draft | Use a specific topic and fill in "Your angle". Verify facts in the sources |
| Empty or thin research | DuckDuckGo search can fail intermittently; retry the draft |

## Safety and privacy notes

- With the default setup, drafting runs entirely on your machine. Only the search query goes to DuckDuckGo.
- The web server listens on `127.0.0.1` only, and its POST routes need a per-run token.
- The app never posts without your action: you click Post on LinkedIn, or confirm in the UI/CLI.
- It uses LinkedIn's official API only and does not scrape LinkedIn.
- Always review drafts: local models can make mistakes, and web snippets can contain misleading text.
- If this is a company laptop, check your organization's policy on installing software and on
  sending work-related content to external services.

## Project files

| File | Purpose |
|---|---|
| `web.py` | Flask web UI |
| `agent.py` | Web search, LLM drafting and edit pass |
| `linkedin.py` | Optional LinkedIn OAuth + API publishing |
| `cli.py` | Command-line interface |
| `requirements.txt` | Python dependencies |
| `drafts/` | Saved drafts (git-ignored) |
