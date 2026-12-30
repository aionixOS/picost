# picostpy-cli

![picostpy TUI preview](assets/preview.jpg)

![Python](https://img.shields.io/badge/python-3.11+-3776AB?style=flat)
![Textual](https://img.shields.io/badge/Textual->=1.0-cba6f7?style=flat)
![aiohttp](https://img.shields.io/badge/aiohttp->=3.10-4c1?style=flat)
![httpx](https://img.shields.io/badge/httpx->=0.27-fe7d37?style=flat)
![PyPI](https://img.shields.io/badge/PyPI-picostpy--cli-000000?style=flat)
![License](https://img.shields.io/badge/License-MIT-dfb317?style=flat)

Hi, I'm Aionix, and this is my project — **picostpy-cli**, a live AI token and spend watchdog that runs right in your terminal.

I built this because it's way too easy to burn money on LLM API calls without noticing, especially when an agent gets stuck in a loop or a prompt quietly gets way bigger than expected. Usually you only find out when the bill shows up. So I wanted something like `htop`, but for your AI API keys — wrap your command, watch every request live, and hit `Ctrl+K` if something goes rogue.

No changes to your existing code are needed. It runs a small local proxy and points standard env vars (`OPENAI_API_BASE`, `OPENAI_BASE_URL`, `ANTHROPIC_BASE_URL`, `GOOGLE_GEMINI_BASE_URL`, `GEMINI_API_BASE`) at it so requests flow straight through the dashboard.

## Install or run without building

Try it with `uvx` or `pipx`:

```bash
uvx picostpy-cli demo
uvx picostpy-cli proxy
pipx run picostpy-cli demo
```

Or install it from PyPI:

```bash
pip install picostpy-cli
```

It installs both `picostpy` and the shorter `picost` command.

## How to use it

Want to see how the dashboard looks without plugging in an API key? Run the built-in simulator:

```bash
picostpy demo
picostpy demo --interval 0.5
```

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

- `Ctrl+K` — Bonk (kill) or restore the selected API key (blocks all keys if the table is empty)
- `p` — Nap (pause or resume forwarding)
- `c` — Sweep (clear the call table and counters)
- `q` — Bye (quit)

## Tech used

- **Python 3.11+**
- **Textual** — terminal UI, live sparkline, mascot, and calls table
- **aiohttp** — lightweight local proxy server
- **httpx** — async forwarding and streaming passthrough
- **Typer** and **Rich** — CLI commands and exit summary
- **Pydantic** — data validation
- **Hatchling** and **uv** — packaging and publishing to PyPI
- **pytest** / **pytest-asyncio** — smoke tests

## Project structure

```text
picost/
├── assets/
│   └── preview.jpg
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
│       ├── demo/
│       │   └── simulator.py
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
