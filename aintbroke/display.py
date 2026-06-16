"""Rich table/panel rendering for aintbroke."""

from __future__ import annotations

import json
from datetime import datetime

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from aintbroke.models import ModelUsage, ProjectSummary, UsageData, WorthRatio
from aintbroke.utils import format_reset


def usage_bar(percent: float, width: int = 8) -> Text:
    """Render a colored usage bar."""
    filled = int(percent / 100 * width)
    filled = max(0, min(width, filled))
    empty = width - filled
    if percent >= 80:
        color = "red"
    elif percent >= 50:
        color = "yellow"
    else:
        color = "green"
    bar = Text("█" * filled + "░" * empty)
    bar.stylize(color)
    return bar


def _quota_summary(data: UsageData) -> str:
    if data.error:
        return f"[red]{data.error}[/red]"
    if data.windows:
        return "\n".join(w.label for w in data.windows)
    if data.credits is not None:
        return f"${data.credits.total:.2f} bal"
    if data.spend:
        if "7d" in data.spend:
            return f"${data.spend['7d']:.2f}/7d"
        if "30d" in data.spend:
            return f"${data.spend['30d']:.2f}/30d"
        if "total" in data.spend:
            return f"${data.spend['total']:.2f} total"
    if data.plan == "Local DB":
        return "Local DB"
    return "—"


def _usage_display(data: UsageData) -> Text:
    text = Text()
    if data.error:
        text.append(data.error, style="red")
        return text

    if data.windows:
        for i, window in enumerate(data.windows):
            if i > 0:
                text.append("\n")
            text.append_text(usage_bar(window.used_percent))
        return text

    if data.credits is not None:
        text.append("—")
        return text

    if data.spend:
        text.append("—")
        return text

    text.append("—")
    return text


def _reset_display(data: UsageData) -> str:
    if data.error:
        return "—"
    if data.windows:
        lines = [format_reset(w.reset_at) for w in data.windows]
        return "\n".join(lines)
    return "—"


def render_status_table(results: list[UsageData], console: Console | None = None) -> None:
    """Print the one-shot provider status table."""
    console = console or Console()

    table = Table(
        title="aintbroke — AI Usage Status",
        show_header=True,
        header_style="bold",
        expand=True,
    )
    table.add_column("Provider", style="cyan", min_width=12)
    table.add_column("Usage", min_width=10)
    table.add_column("Quota", min_width=12)
    table.add_column("Resets In", min_width=12)

    for data in results:
        names = {
            "openrouter": "OpenRouter",
            "openai": "OpenAI",
            "deepseek": "DeepSeek",
            "claude": "Claude",
            "codex": "Codex",
            "gemini": "Gemini",
            "grok": "Grok",
            "opencode": "OpenCode",
        }
        provider_name = names.get(data.provider, data.provider.capitalize())

        table.add_row(
            provider_name,
            _usage_display(data),
            _quota_summary(data),
            _reset_display(data),
        )

    console.print(Panel(table, border_style="blue"))


def render_json(results: list[UsageData]) -> None:
    """Print usage data as JSON."""

    def serialize(obj: object) -> object:
        if isinstance(obj, datetime):
            return obj.isoformat()
        if hasattr(obj, "__dataclass_fields__"):
            from dataclasses import asdict

            return {k: serialize(v) for k, v in asdict(obj).items()}  # type: ignore[call-overload]
        if isinstance(obj, list):
            return [serialize(item) for item in obj]
        if isinstance(obj, dict):
            return {k: serialize(v) for k, v in obj.items()}
        return obj

    output = [serialize(r) for r in results]
    print(json.dumps(output, indent=2))


def _format_tokens(count: int) -> str:
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f}M"
    if count >= 1_000:
        return f"{count / 1_000:.1f}K"
    return str(count)


def render_cost_view(
    results: list[UsageData],
    worth_ratios: list[tuple[UsageData, WorthRatio | None]],
    console: Console | None = None,
) -> None:
    """Print worth ratio and per-model cost breakdown."""
    console = console or Console()
    table = Table(title="aintbroke — Cost Efficiency", expand=True)
    table.add_column("Provider", style="cyan")
    table.add_column("Paid", justify="right")
    table.add_column("Used Value", justify="right")
    table.add_column("Ratio", justify="right")
    table.add_column("Label")

    for data, ratio in worth_ratios:
        if ratio is None:
            continue
        if ratio.label == "Pay per use":
            table.add_row(
                data.provider.capitalize(),
                "—",
                f"${ratio.used_value:.2f}",
                "—",
                ratio.label,
            )
        else:
            color = "green" if ratio.ratio >= 1.0 else "yellow" if ratio.ratio >= 0.5 else "red"
            table.add_row(
                data.provider.capitalize(),
                f"${ratio.paid_amount:.2f}",
                f"${ratio.used_value:.2f}",
                f"[{color}]{ratio.ratio:.2f}[/{color}]",
                ratio.label,
            )

    console.print(Panel(table, border_style="blue"))

    for data, _ in worth_ratios:
        if not data.model_usage:
            continue
        model_table = Table(title=f"{data.provider.capitalize()} — Per-Model", expand=True)
        model_table.add_column("Model")
        model_table.add_column("Tokens", justify="right")
        model_table.add_column("Cost", justify="right")
        for model in data.model_usage[:10]:
            cost = model.cost_usd or model.computed_cost_usd or 0.0
            model_table.add_row(
                model.model_id,
                _format_tokens(model.total_tokens),
                f"${cost:.2f}",
            )
        console.print(model_table)


def render_projects_view(
    projects: list[ProjectSummary],
    console: Console | None = None,
) -> None:
    """Print project-level usage summary."""
    console = console or Console()
    table = Table(title="aintbroke — Project Usage", expand=True)
    table.add_column("Project", style="cyan", min_width=30)
    table.add_column("Sessions", justify="right")
    table.add_column("Models", justify="right")
    table.add_column("Tokens", justify="right")
    table.add_column("Cost", justify="right")

    total_sessions = 0
    total_tokens = 0
    total_cost = 0.0
    all_models: set[str] = set()

    for proj in projects:
        total_sessions += proj.sessions
        total_tokens += proj.total_tokens
        total_cost += proj.total_cost_usd
        for m in proj.models_used:
            all_models.add(m.model_id)
        table.add_row(
            proj.project_path,
            str(proj.sessions),
            str(len(proj.models_used)),
            _format_tokens(proj.total_tokens),
            f"${proj.total_cost_usd:.2f}",
        )

    table.add_section()
    table.add_row(
        "TOTAL",
        str(total_sessions),
        str(len(all_models)),
        _format_tokens(total_tokens),
        f"[bold]${total_cost:.2f}[/bold]",
    )

    console.print(Panel(table, border_style="blue"))


def render_models_view(
    models: list[ModelUsage],
    console: Console | None = None,
) -> None:
    """Print per-model usage across all sources."""
    console = console or Console()
    table = Table(title="aintbroke — Per-Model Usage", expand=True)
    table.add_column("Provider", style="cyan")
    table.add_column("Model")
    table.add_column("Input", justify="right")
    table.add_column("Output", justify="right")
    table.add_column("Cost", justify="right")

    total_cost = 0.0
    for model in models:
        cost = model.cost_usd or model.computed_cost_usd or 0.0
        total_cost += cost
        table.add_row(
            model.provider,
            model.model_id,
            _format_tokens(model.input_tokens),
            _format_tokens(model.output_tokens),
            f"${cost:.2f}",
        )

    if models:
        table.add_section()
        table.add_row("", "", "", "TOTAL", f"[bold]${total_cost:.2f}[/bold]")

    console.print(Panel(table, border_style="blue"))


SPARK_CHARS = " ▁▂▃▄▅▆▇█"


def sparkline(values: list[float], width: int = 24) -> str:
    """Render ASCII sparkline from numeric values."""
    if not values:
        return "░" * width
    if len(values) > width:
        step = len(values) / width
        values = [values[int(i * step)] for i in range(width)]
    max_val = max(values) or 1.0
    result = []
    for v in values:
        idx = int((v / max_val) * (len(SPARK_CHARS) - 1))
        result.append(SPARK_CHARS[idx])
    return "".join(result).ljust(width, "░")


def render_history_view(
    provider_filter: str | None = None,
    days: int = 90,
    console: Console | None = None,
) -> None:
    """Print history trends with ASCII sparklines."""
    from collections import defaultdict

    from aintbroke.db import get_daily_spend_by_provider, get_quota_history, get_snapshots

    console = console or Console()
    lines: list[str] = []

    spend_providers = ["openai", "claude", "opencode"]
    if provider_filter:
        spend_providers = [provider_filter] if provider_filter in spend_providers else []

    for provider in spend_providers:
        daily = get_daily_spend_by_provider(provider, days=days)
        if not daily:
            continue

        monthly: dict[str, float] = defaultdict(float)
        for d, amount in daily:
            key = d.strftime("%b '%y")
            monthly[key] += amount

        lines.append(f"[bold cyan]{provider.capitalize()} Spend ($USD)[/bold cyan]")
        max_monthly = max(monthly.values()) or 1.0
        for month, amount in sorted(monthly.items(), reverse=True)[:6]:
            bar_width = int((amount / max_monthly) * 28)
            bar = "█" * bar_width + "░" * (28 - bar_width)
            lines.append(f"  {month} {bar}  ${amount:.2f}")
        lines.append("")

    quota_providers = ["claude", "codex", "gemini", "grok"]
    if provider_filter:
        quota_providers = [provider_filter] if provider_filter in quota_providers else []

    for provider in quota_providers:
        history = get_quota_history(provider, label="Weekly", days=days)
        if not history:
            history = get_quota_history(provider, label="Session", days=days)
        if not history:
            snapshots = get_snapshots(provider=provider, days=days)
            for snap in reversed(snapshots[-8:]):
                if snap.windows:
                    history.append((snap.timestamp, snap.windows[0].used_percent))
        if not history:
            continue

        lines.append(f"[bold cyan]{provider.capitalize()} Usage %[/bold cyan]")
        for ts, pct in history[-8:]:
            bar = sparkline([pct], width=8)
            date_str = ts.strftime("%b %d")
            lines.append(f"  {date_str} {bar}  {pct:.0f}%")
        lines.append("")

    if not provider_filter:
        lines.append(
            "[yellow]⚠ Gemini, Codex, DeepSeek, Grok: Limited historical data[/yellow]\n"
            "[dim]Run aintbroke regularly to build local snapshot history.[/dim]"
        )
    elif provider_filter in {"gemini", "codex", "deepseek", "grok"}:
        snapshots = get_snapshots(provider=provider_filter, days=days)
        if not snapshots:
            lines.append(
                f"[yellow]⚠ {provider_filter.capitalize()}: No historical data yet.[/yellow]\n"
                "[dim]Start running aintbroke regularly to build history.[/dim]"
            )

    if not lines:
        lines.append("[dim]No history data yet. Run `aintbroke check` to start collecting.[/dim]")

    title = f"aintbroke — History (Last {days} Days)"
    console.print(Panel("\n".join(lines), title=title, border_style="blue"))
