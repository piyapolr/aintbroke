"""Rich table/panel rendering for aintbroke."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from aintbroke.models import UsageData


def format_duration(seconds: float) -> str:
    """Format seconds as human-readable duration (e.g. '2h 15m')."""
    if seconds <= 0:
        return "now"
    total = int(seconds)
    days, remainder = divmod(total, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, _ = divmod(remainder, 60)
    parts: list[str] = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes or not parts:
        parts.append(f"{minutes}m")
    return " ".join(parts)


def format_reset(reset_at: datetime | None) -> str:
    """Format time until quota reset."""
    if reset_at is None:
        return "—"
    now = datetime.now(timezone.utc)
    if reset_at.tzinfo is None:
        reset_at = reset_at.replace(tzinfo=timezone.utc)
    delta = (reset_at - now).total_seconds()
    if delta <= 0:
        return "now"
    return format_duration(delta)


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
        provider_name = data.provider.capitalize()
        if data.provider == "openrouter":
            provider_name = "OpenRouter"
        elif data.provider == "openai":
            provider_name = "OpenAI"
        elif data.provider == "deepseek":
            provider_name = "DeepSeek"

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

            return {k: serialize(v) for k, v in asdict(obj).items()}
        if isinstance(obj, list):
            return [serialize(item) for item in obj]
        if isinstance(obj, dict):
            return {k: serialize(v) for k, v in obj.items()}
        return obj

    output = [serialize(r) for r in results]
    print(json.dumps(output, indent=2))
