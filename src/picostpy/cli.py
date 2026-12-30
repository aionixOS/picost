from __future__ import annotations

import asyncio
import os
import subprocess
from typing import Optional

import typer
from rich.console import Console

from picostpy import __version__
from picostpy.core.config import load_config
from picostpy.demo.simulator import DemoSimulator
from picostpy.proxy.server import ProxyServer
from picostpy.tui.app import WatchdogApp

app = typer.Typer(add_completion=False, no_args_is_help=True)
console = Console()


def _build_child_env(base_url: str) -> dict[str, str]:
    env = dict(os.environ)
    env["OPENAI_API_BASE"] = f"{base_url}/v1"
    env["OPENAI_BASE_URL"] = f"{base_url}/v1"
    env["ANTHROPIC_BASE_URL"] = base_url
    env["GOOGLE_GEMINI_BASE_URL"] = base_url
    env["GEMINI_API_BASE"] = base_url
    env["PICOST_PROXY_URL"] = base_url
    return env


def _print_summary(proxy: ProxyServer) -> None:
    t = proxy.tracker
    console.print(
        f"[bold]picostpy[/bold] summary: "
        f"spend=[green]${t.total_cost_usd:.5f}[/green] "
        f"calls={t.total_calls} "
        f"in={t.total_input_tokens} "
        f"out={t.total_output_tokens} "
        f"blocked={t.blocked_calls}"
    )


async def _run_with_tui(
    proxy: ProxyServer,
    command: list[str] | None,
) -> int:
    await proxy.start()
    proc: subprocess.Popen[bytes] | None = None
    try:
        if command:
            env = _build_child_env(proxy.base_url)
            proc = subprocess.Popen(command, env=env)
        tui = WatchdogApp(proxy=proxy, config=proxy.config)
        await tui.run_async()
        return proc.returncode if proc and proc.returncode is not None else 0
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
        await proxy.stop()


async def _run_demo_with_tui(proxy: ProxyServer, interval: float) -> None:
    sim = DemoSimulator(proxy=proxy, interval_sec=interval)
    sim_task = asyncio.create_task(sim.run())
    try:
        tui = WatchdogApp(proxy=proxy, config=proxy.config)
        await tui.run_async()
    finally:
        sim.stop()
        sim_task.cancel()
        try:
            await sim_task
        except asyncio.CancelledError:
            pass


@app.command("version")
def version_cmd() -> None:
    console.print(f"picostpy-cli {__version__}")


@app.command("demo")
def demo_cmd(
    interval: float = typer.Option(0.9, "--interval", "-i"),
) -> None:
    config = load_config()
    proxy = ProxyServer(config=config)
    asyncio.run(_run_demo_with_tui(proxy, interval=interval))
    _print_summary(proxy)


@app.command("proxy")
def proxy_cmd(
    host: Optional[str] = typer.Option(None, "--host", "-h"),
    port: Optional[int] = typer.Option(None, "--port", "-p"),
    no_tui: bool = typer.Option(False, "--no-tui"),
) -> None:
    config = load_config()
    if host is not None:
        config.proxy.host = host
    if port is not None:
        config.proxy.port = port
    proxy = ProxyServer(config=config)
    if no_tui:
        console.print(f"picostpy proxy listening on [bold]{proxy.base_url}[/bold]")
        try:
            asyncio.run(proxy.run_forever())
        except KeyboardInterrupt:
            pass
    else:
        asyncio.run(_run_with_tui(proxy, command=None))
    _print_summary(proxy)


@app.command("run", context_settings={"allow_extra_args": True, "ignore_unknown_options": True})
def run_cmd(
    ctx: typer.Context,
    port: int = typer.Option(0, "--port", "-p"),
) -> None:
    command = list(ctx.args)
    if not command:
        console.print("[red]Provide a command to run, e.g. picostpy run python app.py[/red]")
        raise typer.Exit(code=1)
    config = load_config()
    config.proxy.port = port
    proxy = ProxyServer(config=config)
    exit_code = asyncio.run(_run_with_tui(proxy, command=command))
    _print_summary(proxy)
    if exit_code != 0:
        raise typer.Exit(code=exit_code)
