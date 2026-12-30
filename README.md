# picostpy-cli

Hi, I'm Aionix, and this is my project — **picostpy-cli**, a live AI token and spend watchdog that runs right in your terminal.

I built this because it's way too easy to burn money on LLM API calls without noticing, especially when an agent gets stuck in a loop or a prompt quietly gets way bigger than expected. Usually you only find out when the bill shows up. So I wanted something like `htop`, but for your AI API keys — wrap your command, watch every request live, and hit `Ctrl+K` if something goes rogue.

No changes to your existing code are needed. It runs a small local proxy and points standard env vars (`OPENAI_API_BASE`, `OPENAI_BASE_URL`, `ANTHROPIC_BASE_URL`, `GOOGLE_GEMINI_BASE_URL`, `GEMINI_API_BASE`) at it so requests flow straight through the dashboard.

## Install or run without building

Try it with `uvx` or `pipx`:

```bash
uvx picostpy-cli proxy
pipx run picostpy-cli proxy
```

Or install it from PyPI:

```bash
pip install picostpy-cli
```

It installs both `picostpy` and the shorter `picost` command.

## How to use it

Wrap any script or agent command:

```bash
picostpy run python my_agent.py
```

Or run the proxy by itself:

```bash
picostpy proxy --port 8787
picostpy proxy --port 8787 --no-tui
```

Check the installed version:

```bash
picostpy version
```

### Hotkeys inside the dashboard

- `Ctrl+K` — Kill or restore the selected API key (blocks all keys if the table is empty)
- `p` — Pause or resume forwarding
- `c` — Clear the call table and counters
- `q` — Quit

## Tech used

- **Python 3.11+**
- **Textual** — terminal UI, live sparkline, and calls table
- **aiohttp** — lightweight local proxy server
- **httpx** — async forwarding and streaming passthrough
- **Typer** and **Rich** — CLI commands and exit summary
- **Pydantic** — data validation
- **Hatchling** and **uv** — packaging and publishing to PyPI
- **pytest** / **pytest-asyncio** — smoke tests

## Project structure

```text
picost/
├── pyproject.toml
├── README.md
├── src/
│   └── picostpy/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── core/
│       │   ├── config.py
│       │   ├── events.py
│       │   ├── models.py
│       │   ├── pricing.py
│       │   └── tracker.py
│       ├── data/
│       │   └── prices.json
│       ├── proxy/
│       │   ├── forwarder.py
│       │   ├── server.py
│       │   └── sse.py
│       └── tui/
│           ├── app.py
│           ├── theme.tcss
│           └── widgets.py
└── tests/
    └── test_smoke.py
```

If you run into a bug or want to mess around with it, feel free to open an issue or send a PR.
