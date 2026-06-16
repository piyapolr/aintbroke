from aintbroke.providers.base import Provider
from aintbroke.providers.claude import ClaudeProvider
from aintbroke.providers.codex import CodexProvider
from aintbroke.providers.deepseek import DeepSeekProvider
from aintbroke.providers.gemini import GeminiProvider
from aintbroke.providers.grok import GrokProvider
from aintbroke.providers.openai import OpenAIProvider
from aintbroke.providers.opencode import OpenCodeProvider
from aintbroke.providers.openrouter import OpenRouterProvider

PROVIDERS: dict[str, type[Provider]] = {
    "claude": ClaudeProvider,
    "openai": OpenAIProvider,
    "codex": CodexProvider,
    "gemini": GeminiProvider,
    "openrouter": OpenRouterProvider,
    "deepseek": DeepSeekProvider,
    "opencode": OpenCodeProvider,
    "grok": GrokProvider,
}

__all__ = ["Provider", "PROVIDERS"]
