"""Click CLI for aintbroke."""

from __future__ import annotations

import asyncio

import click
from rich.console import Console

from aintbroke.config import load_config
from aintbroke.display import render_json, render_status_table
from aintbroke.models import UsageData
from aintbroke.providers import PROVIDERS
from aintbroke.providers.base import Provider


async def fetch_all(
    provider_filter: str | None = None,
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
        return await provider.fetch()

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
        results = asyncio.run(fetch_all(provider_filter))
    except click.ClickException:
        raise
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    if output_format == "json":
        render_json(results)
    else:
        render_status_table(results, Console())


def main() -> None:
    cli()
