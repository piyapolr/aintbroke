"""Click CLI for aintbroke."""

from __future__ import annotations

import asyncio
from datetime import date

import click
from rich.console import Console

from aintbroke.config import load_config
from aintbroke.cost import aggregate_model_usage, calculate_worth_ratio
from aintbroke.db import save_model_usage_daily, save_snapshot
from aintbroke.display import (
    render_cost_view,
    render_json,
    render_models_view,
    render_projects_view,
    render_status_table,
)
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
            return UsageData(
                provider=name,
                error="Not configured",
            )
        data = await provider.fetch()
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
        from dataclasses import asdict

        output = [
            {"provider": d.provider, "worth_ratio": asdict(r)}
            for d, r in worth_ratios
        ]
        import json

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
        import json
        from dataclasses import asdict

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
        import json
        from dataclasses import asdict

        print(json.dumps([asdict(m) for m in all_models], indent=2))
    else:
        render_models_view(all_models, Console())


def main() -> None:
    cli()
