from aintbroke.providers.base import Provider
from aintbroke.providers.deepseek import DeepSeekProvider
from aintbroke.providers.openai import OpenAIProvider
from aintbroke.providers.openrouter import OpenRouterProvider

PROVIDERS: dict[str, type[Provider]] = {
    "deepseek": DeepSeekProvider,
    "openrouter": OpenRouterProvider,
    "openai": OpenAIProvider,
}

__all__ = ["Provider", "PROVIDERS"]
