"""Provider protocol for aintbroke."""

from __future__ import annotations

from abc import ABC, abstractmethod

from aintbroke.models import UsageData


class Provider(ABC):
    """Base class for all usage providers."""

    name: str = ""

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if credentials are configured for this provider."""

    @abstractmethod
    async def fetch(self) -> UsageData:
        """Fetch current usage data from the provider."""
