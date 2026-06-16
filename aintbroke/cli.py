"""Click CLI for aintbroke."""

from __future__ import annotations

import asyncio
import json
from dataclasses import asdict
from datetime import date

import click
import httpx
from rich.console import Console

from aintbroke.config import ALL_PROVIDERS, load_config, save_config
from aintbroke.cost import aggregate_model_usage, calculate_worth_ratio
from aintbroke.db import (
    get_latest_snapshot,
    save_model_usage_daily,
    save_snapshot,
    snapshot_to_usage_data,
)
from aintbroke.display import (
    render_cost_view,
    render_history_view,
    render_json,
    render_models_view,
    render_projects_view,
    render_status_table,
)
from aintbroke.errors import format_request_error, not_configured
from aintbroke.models import UsageData
from aintbroke.providers import PROVIDERS
from aintbroke.providers.base import Provider
from aintbroke.providers.opencode import OpenCodeProvider


async def fetch_all(
    provider_filter: str | None = None,
    save_history: bool = False,
) -> list[UsageData]:
    """Fetch usage data from all enabled providers."""
    config = load_config()
    enabled = [name for name in config.enabled_providers() if name in PROVIDERS]

    if provider_filter:
        if provider_filter not in PROVIDERS:
            raise click.ClickException(
                f"Unknown provider '{provider_filter}'. "
                f"Available: {', '.join(PROVIDERS.keys())}"
            )
        enabled = [provider_filter]

    async def fetch_one(name: str) -> UsageData:
        provider_cls = PROVIDERS[name]
        provider: Provider = provider_cls()
        if not provider.is_available():
            return UsageData(provider=name, error=not_configured(name))
        try:
            data = await provider.fetch()
        except httpx.RequestError as exc:
            stale = get_latest_snapshot(name)
            if stale:
                return snapshot_to_usage_data(stale, stale=True)
            return UsageData(provider=name, error=format_request_error(exc))
        if data.error and "Offline" in data.error:
            stale = get_latest_snapshot(name)
            if stale:
                return snapshot_to_usage_data(stale, stale=True)
        if save_history and not data.error:
            save_snapshot(data)
            if data.model_usage:
                save_model_usage_daily(date.today(), name, data.model_usage)
        return data

    tasks = [fetch_one(name) for name in enabled]
    results = await asyncio.gather(*tasks)
    return list(results)


@click.group(invoke_without_command=True)
@click.pass_context
@click.option("--format", "output_format", type=click.Choice(["table", "json"]), default="table")
@click.option(
    "--provider", "provider_filter", type=str, default=None, help="Filter to one provider"
)
def cli(ctx: click.Context, output_format: str, provider_filter: str | None) -> None:
    """Are we AI-broke yet? Track AI coding provider usage."""
    if ctx.invoked_subcommand is None:
        ctx.invoke(check, output_format=output_format, provider_filter=provider_filter)


@cli.command()
@click.option("--format", "output_format", type=click.Choice(["table", "json"]), default="table")
@click.option(
    "--provider", "provider_filter", type=str, default=None, help="Filter to one provider"
)
def check(output_format: str, provider_filter: str | None) -> None:
    """Fetch and display usage status for all providers."""
    try:
        results = asyncio.run(fetch_all(provider_filter, save_history=True))
    except click.ClickException:
        raise
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    if output_format == "json":
        render_json(results)
    else:
        render_status_table(results, Console())


@cli.command()
def watch() -> None:
    """Launch the live Textual dashboard."""
    from aintbroke.app import run_dashboard

    run_dashboard()


@cli.command()
@click.option("--days", default=90, help="Number of days of history")
@click.option("--provider", "provider_filter", default=None, help="Filter by provider")
@click.option("--format", "output_format", type=click.Choice(["table", "json"]), default="table")
def history(days: int, provider_filter: str | None, output_format: str) -> None:
    """Show usage history trends."""
    from aintbroke.backfill import run_backfill_if_needed
    from aintbroke.db import get_daily_spend_by_provider, get_quota_history

    asyncio.run(run_backfill_if_needed(days=days))

    if output_format == "json":
        data: dict = {"days": days, "providers": {}}
        for name in PROVIDERS:
            if provider_filter and name != provider_filter:
                continue
            spend = get_daily_spend_by_provider(name, days=days)
            quota = get_quota_history(name, days=days)
            if spend or quota:
                data["providers"][name] = {
                    "spend": [(d.isoformat(), v) for d, v in spend],
                    "quota": [(t.isoformat(), v) for t, v in quota],
                }
        print(json.dumps(data, indent=2))
    else:
        render_history_view(provider_filter, days=days, console=Console())


@cli.group(invoke_without_command=True)
@click.pass_context
def config(ctx: click.Context) -> None:
    """Manage aintbroke configuration."""
    if ctx.invoked_subcommand is None:
        ctx.invoke(config_show)


@config.command("show")
def config_show() -> None:
    """Show current configuration."""
    cfg = load_config()
    output = {
        "providers": {
            name: {
                "enabled": cfg.get_provider(name).enabled,
                "source": cfg.get_provider(name).source,
                "budget_monthly": cfg.get_provider(name).budget_monthly,
            }
            for name in ALL_PROVIDERS
        },
        "display": {
            "refresh_interval": cfg.display.refresh_interval,
            "currency": cfg.display.currency,
        },
    }
    print(json.dumps(output, indent=2))


@config.command("set-budget")
@click.argument("provider")
@click.argument("amount", type=float)
@click.option("--monthly", is_flag=True, default=True, help="Set monthly budget")
def config_set_budget(provider: str, amount: float, monthly: bool) -> None:
    """Set monthly budget for a provider."""
    if provider not in ALL_PROVIDERS:
        raise click.ClickException(f"Unknown provider '{provider}'")
    cfg = load_config()
    prov = cfg.get_provider(provider)
    if monthly:
        prov.budget_monthly = amount
    cfg.providers[provider] = prov
    save_config(cfg)
    click.echo(f"Set {provider} monthly budget to ${amount:.2f}")


@config.command("enable")
@click.argument("provider")
def config_enable(provider: str) -> None:
    """Enable a provider."""
    if provider not in ALL_PROVIDERS:
        raise click.ClickException(f"Unknown provider '{provider}'")
    cfg = load_config()
    prov = cfg.get_provider(provider)
    prov.enabled = True
    cfg.providers[provider] = prov
    save_config(cfg)
    click.echo(f"Enabled {provider}")


@config.command("disable")
@click.argument("provider")
def config_disable(provider: str) -> None:
    """Disable a provider."""
    if provider not in ALL_PROVIDERS:
        raise click.ClickException(f"Unknown provider '{provider}'")
    cfg = load_config()
    prov = cfg.get_provider(provider)
    prov.enabled = False
    cfg.providers[provider] = prov
    save_config(cfg)
    click.echo(f"Disabled {provider}")


@cli.command()
@click.option("--format", "output_format", type=click.Choice(["table", "json"]), default="table")
def cost(output_format: str) -> None:
    """Show cost efficiency and worth ratio."""
    try:
        results = asyncio.run(fetch_all())
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    worth_ratios = [(data, calculate_worth_ratio(data)) for data in results]
    worth_ratios = [(d, r) for d, r in worth_ratios if r is not None]

    if output_format == "json":
        output = [
            {"provider": d.provider, "worth_ratio": asdict(r)}  # type: ignore[arg-type]
            for d, r in worth_ratios
            if r is not None
        ]
        print(json.dumps(output, indent=2))
    else:
        render_cost_view(results, worth_ratios, Console())


@cli.command()
@click.option("--format", "output_format", type=click.Choice(["table", "json"]), default="table")
def projects(output_format: str) -> None:
    """Show project-level usage from OpenCode DB."""
    provider = OpenCodeProvider()
    if not provider.is_available():
        raise click.ClickException("OpenCode DB not found at ~/.local/share/opencode/opencode.db")

    summaries = provider.get_project_summaries()

    if output_format == "json":
        print(json.dumps([asdict(s) for s in summaries], indent=2, default=str))
    else:
        render_projects_view(summaries, Console())


@cli.command()
@click.option("--format", "output_format", type=click.Choice(["table", "json"]), default="table")
def models(output_format: str) -> None:
    """Show per-model usage across all providers."""
    try:
        results = asyncio.run(fetch_all())
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    all_models = aggregate_model_usage(results)

    if output_format == "json":
        print(json.dumps([asdict(m) for m in all_models], indent=2))
    else:
        render_models_view(all_models, Console())


def main() -> None:
    cli()
