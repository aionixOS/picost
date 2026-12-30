# picostpy-cli

Live AI Token & Spend Watchdog for your terminal. Think of it as `htop` for LLM API keys and local models.

Zero code changes required: wrap your command with `picostpy run` (or `picost run`) to intercept OpenAI, Anthropic, Gemini, and local Ollama API calls through a lightweight local proxy with a live Textual dashboard.

## Install / Run

Run without building using `uvx` or `pipx`:

```bash
uvx picostpy-cli demo
uvx picostpy-cli proxy
pipx run picostpy-cli demo
```

Or install from PyPI:

```bash
pip install picostpy-cli
```

## Usage

Try the live dashboard immediately with simulated API calls (no API keys required):

```bash
picostpy demo
picostpy demo --interval 0.5
```

Wrap any command (automatically sets `OPENAI_API_BASE`, `OPENAI_BASE_URL`, `ANTHROPIC_BASE_URL`, `GOOGLE_GEMINI_BASE_URL`, and `GEMINI_API_BASE`):

```bash
picostpy run python my_agent.py
```

Run as a standalone local proxy:

```bash
picostpy proxy --port 8787
picostpy proxy --port 8787 --no-tui
```

## Hotkeys

- `Ctrl+K` — Kill/restore the selected API key (or all keys if the table is empty)
- `p` — Pause/resume forwarding
- `c` — Clear live call table and counters
- `q` — Quit dashboard

## Roadmap

Phase 1 (current): Local proxy, OpenAI/Anthropic/Gemini/Ollama forwarding, SSE streaming token parsing, live cost & tok/s sparkline, Textual TUI, `Ctrl+K` kill switch, built-in `demo` simulator, and `run` / `proxy` CLI commands.

Phase 2: Auto loop detection, budget circuit breakers, live model downgrade/fallback routing, prompt cache & bloat analytics, what-if cost comparator, SQLite session vault/replay/diff, and desktop/webhook alerts.
