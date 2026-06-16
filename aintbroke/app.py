"""Textual TUI dashboard for aintbroke."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.timer import Timer
from textual.widgets import Footer, Header, Static, TabbedContent, TabPane

from aintbroke.config import load_config
from aintbroke.cost import calculate_worth_ratio
from aintbroke.db import save_model_usage_daily, save_snapshot
from aintbroke.models import UsageData
from aintbroke.providers import PROVIDERS
from aintbroke.providers.base import Provider
from aintbroke.utils import format_reset

PROVIDER_ORDER = [
    "claude",
    "openai",
    "codex",
    "gemini",
    "openrouter",
    "deepseek",
    "opencode",
    "grok",
]

PROVIDER_LABELS = {
    "claude": "Claude",
    "openai": "OpenAI",
    "codex": "Codex",
    "gemini": "Gemini",
    "openrouter": "OpenRouter",
    "deepseek": "DeepSeek",
    "opencode": "OpenCode",
    "grok": "Grok",
}


class ProviderPanel(Static):
    """Displays usage data for a single provider."""

    def __init__(self, provider_name: str, **kwargs) -> None:
        super().__init__(**kwargs)
        self.provider_name = provider_name
        self._data: UsageData | None = None

    def update_data(self, data: UsageData) -> None:
        self._data = data
        self._render_content()

    def _render_content(self) -> None:
        if not self._data:
            self.update("Loading...")
            return

        data = self._data
        lines: list[str] = []

        if data.error:
            lines.append(f"[red]Error: {data.error}[/red]")
        else:
            if data.identity:
                lines.append(f"[bold]Account:[/bold] {data.identity}")
            if data.plan:
                lines.append(f"[bold]Plan:[/bold] {data.plan}")
            lines.append("")

            if data.windows:
                lines.append("[bold underline]Quota Windows[/bold underline]")
                for window in data.windows:
                    bar = self._bar_text(window.used_percent)
                    reset = format_reset(window.reset_at)
                    lines.append(
                        f"  {window.label}: {bar} {window.used_percent:.0f}%  "
                        f"[dim]Resets in {reset}[/dim]"
                    )
                lines.append("")

            if data.credits:
                lines.append(
                    f"[bold]Credits:[/bold] ${data.credits.total:.2f} "
                    f"({data.credits.currency})"
                )

            if data.spend:
                spend_parts = []
                for key in ("today", "7d", "30d", "total"):
                    if key in data.spend:
                        spend_parts.append(f"{key}: ${data.spend[key]:.2f}")
                if spend_parts:
                    lines.append(f"[bold]Spend:[/bold] {', '.join(spend_parts)}")

            if data.model_usage:
                lines.append("")
                lines.append("[bold underline]Per-Model Cost[/bold underline]")
                for model in data.model_usage[:8]:
                    cost = model.cost_usd or model.computed_cost_usd or 0.0
                    tokens = model.total_tokens or (model.input_tokens + model.output_tokens)
                    if tokens >= 1_000_000:
                        tok_str = f"{tokens / 1_000_000:.1f}M"
                    elif tokens >= 1_000:
                        tok_str = f"{tokens / 1_000:.1f}K"
                    else:
                        tok_str = str(tokens)
                    lines.append(f"  {model.model_id}: ${cost:.2f} ({tok_str} tokens)")

                ratio = calculate_worth_ratio(data)
                if ratio and ratio.label != "Pay per use":
                    color = "green" if ratio.ratio >= 1.0 else "yellow"
                    lines.append("")
                    lines.append(
                        f"[bold]Worth Ratio:[/bold] [{color}]{ratio.ratio:.2f}[/] "
                        f"({ratio.label})"
                    )

        self.update("\n".join(lines) if lines else "[dim]No data[/dim]")

    @staticmethod
    def _bar_text(percent: float, width: int = 12) -> str:
        filled = int(percent / 100 * width)
        filled = max(0, min(width, filled))
        empty = width - filled
        if percent >= 80:
            color = "red"
        elif percent >= 50:
            color = "yellow"
        else:
            color = "green"
        return f"[{color}]{'█' * filled}{'░' * empty}[/{color}]"


class AintbrokeApp(App):
    """Live dashboard for AI provider usage."""

    TITLE = "aintbroke"
    CSS = """
    ProviderPanel {
        padding: 1 2;
        height: 1fr;
    }
    #status-bar {
        height: 1;
        padding: 0 1;
        background: $surface;
    }
    TabPane {
        padding: 0;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("r", "refresh", "Refresh"),
        Binding("left", "prev_tab", "Prev", show=False),
        Binding("right", "next_tab", "Next", show=False),
        Binding("1", "goto_tab(0)", "Claude", show=False),
        Binding("2", "goto_tab(1)", "OpenAI", show=False),
        Binding("3", "goto_tab(2)", "Codex", show=False),
        Binding("4", "goto_tab(3)", "Gemini", show=False),
        Binding("5", "goto_tab(4)", "OpenRouter", show=False),
        Binding("6", "goto_tab(5)", "DeepSeek", show=False),
        Binding("7", "goto_tab(6)", "OpenCode", show=False),
        Binding("8", "goto_tab(7)", "Grok", show=False),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._config = load_config()
        self._results: dict[str, UsageData] = {}
        self._refresh_timer: Timer | None = None
        self._countdown_timer: Timer | None = None
        self._last_refresh: datetime | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("Loading...", id="status-bar")
        with TabbedContent():
            for name in PROVIDER_ORDER:
                label = PROVIDER_LABELS.get(name, name.capitalize())
                with TabPane(label, id=f"tab-{name}"):
                    yield ProviderPanel(name, id=f"panel-{name}")
        yield Footer()

    def on_mount(self) -> None:
        interval = self._config.display.refresh_interval
        self._refresh_timer = self.set_interval(interval, self._scheduled_refresh)
        self._countdown_timer = self.set_interval(1, self._update_status)
        self._do_refresh()

    def _update_status(self) -> None:
        status = self.query_one("#status-bar", Static)
        if self._last_refresh:
            elapsed = (datetime.now(timezone.utc) - self._last_refresh).total_seconds()
            interval = self._config.display.refresh_interval
            remaining = max(0, int(interval - elapsed))
            status.update(
                f"Last refresh: {self._last_refresh.strftime('%H:%M:%S')}  "
                f"Next in {remaining}s  |  r=refresh  ←/→=tabs  1-8=jump  q=quit"
            )
        else:
            status.update("Refreshing...")

    @work(exclusive=True)
    async def _do_refresh(self) -> None:
        config = self._config
        enabled = [n for n in config.enabled_providers() if n in PROVIDERS]

        async def fetch_one(name: str) -> tuple[str, UsageData]:
            provider_cls = PROVIDERS[name]
            provider: Provider = provider_cls()
            if not provider.is_available():
                return name, UsageData(provider=name, error="Not configured")
            data = await provider.fetch()
            if not data.error:
                save_snapshot(data)
                if data.model_usage:
                    save_model_usage_daily(date.today(), name, data.model_usage)
            return name, data

        results = await asyncio.gather(*[fetch_one(n) for n in enabled])
        self._results = dict(results)
        self._last_refresh = datetime.now(timezone.utc)

        for name, data in self._results.items():
            try:
                panel = self.query_one(f"#panel-{name}", ProviderPanel)
                panel.update_data(data)
            except Exception:
                pass

        self._update_status()

    def action_refresh(self) -> None:
        self._do_refresh()

    def _scheduled_refresh(self) -> None:
        self._do_refresh()

    def action_prev_tab(self) -> None:
        tabs = self.query_one(TabbedContent)
        tabs.active = "previous"

    def action_next_tab(self) -> None:
        tabs = self.query_one(TabbedContent)
        tabs.active = "next"

    def action_goto_tab(self, index: int) -> None:
        if 0 <= index < len(PROVIDER_ORDER):
            tabs = self.query_one(TabbedContent)
            tabs.active = f"tab-{PROVIDER_ORDER[index]}"


def run_dashboard() -> None:
    """Launch the Textual dashboard."""
    app = AintbrokeApp()
    app.run()
