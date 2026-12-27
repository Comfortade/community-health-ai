"""Lazy provider loading, serialized inference, timeout and resource tracking."""

from __future__ import annotations

import asyncio
import inspect
import resource
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol


class UnloadableProvider(Protocol):
    """Minimal lifecycle contract for any configured inference provider."""

    async def unload(self) -> None: ...


ProviderFactory = Callable[[], Awaitable[UnloadableProvider]]


@dataclass(frozen=True)
class InferenceMeasurement:
    """Local process metrics measured around one provider call."""

    provider_name: str
    latency_ms: float
    process_peak_memory_bytes: int
    succeeded: bool


class ProviderCallError(RuntimeError):
    """Sanitized failure that does not expose prompts, paths or patient text."""

    def __init__(self, provider_name: str, reason: str) -> None:
        self.provider_name = provider_name
        self.reason = reason
        super().__init__(f"provider {provider_name!r} {reason}")


class ModelManager:
    """Cache providers lazily and allow one inference call at a time."""

    def __init__(self, default_timeout_seconds: float = 90.0) -> None:
        if default_timeout_seconds <= 0:
            raise ValueError("default timeout must be positive")
        self.default_timeout_seconds = default_timeout_seconds
        self._factories: dict[str, ProviderFactory] = {}
        self._providers: dict[str, UnloadableProvider] = {}
        self._provider_load_locks: dict[str, asyncio.Lock] = {}
        self._inference_lock = asyncio.Lock()
        self._measurements: list[InferenceMeasurement] = []

    def register(self, name: str, factory: ProviderFactory) -> None:
        """Register a lazy factory once; registration never imports a model."""
        if not name.strip():
            raise ValueError("provider name must not be empty")
        if name in self._factories:
            raise ValueError(f"provider {name!r} is already registered")
        self._factories[name] = factory
        self._provider_load_locks[name] = asyncio.Lock()

    @property
    def measurements(self) -> tuple[InferenceMeasurement, ...]:
        """Return an immutable snapshot of recent non-content metrics."""
        return tuple(self._measurements)

    @property
    def loaded_providers(self) -> tuple[str, ...]:
        """List provider keys without exposing local paths or credentials."""
        return tuple(sorted(self._providers))

    async def invoke(
        self,
        provider_name: str,
        method_name: str,
        request: Any,
        *,
        timeout_seconds: float | None = None,
    ) -> Any:
        """Load and invoke one async provider method within a bounded timeout."""
        if provider_name not in self._factories:
            raise ProviderCallError(provider_name, "is not configured")
        timeout = timeout_seconds or self.default_timeout_seconds
        if timeout <= 0:
            raise ValueError("timeout must be positive")

        async with self._inference_lock:
            provider = await self._get_provider(provider_name)
            method = getattr(provider, method_name, None)
            if method is None or not callable(method):
                raise ProviderCallError(provider_name, "does not support this operation")
            start = time.perf_counter()
            try:
                async with asyncio.timeout(timeout):
                    result = method(request)
                    if not inspect.isawaitable(result):
                        raise ProviderCallError(provider_name, "returned an invalid operation")
                    value = await result
            except TimeoutError as exc:
                self._record(provider_name, start, succeeded=False)
                raise ProviderCallError(provider_name, "timed out") from exc
            except ProviderCallError:
                self._record(provider_name, start, succeeded=False)
                raise
            except Exception as exc:
                self._record(provider_name, start, succeeded=False)
                raise ProviderCallError(provider_name, "failed during inference") from exc
            self._record(provider_name, start, succeeded=True)
            return value

    async def unload(self, provider_name: str) -> None:
        """Release one loaded provider; repeated calls are harmless."""
        provider = self._providers.pop(provider_name, None)
        if provider is not None:
            async with self._inference_lock:
                await provider.unload()

    async def unload_all(self) -> None:
        """Release all currently loaded providers one at a time."""
        for provider_name in tuple(self._providers):
            await self.unload(provider_name)

    async def _get_provider(self, provider_name: str) -> UnloadableProvider:
        provider = self._providers.get(provider_name)
        if provider is not None:
            return provider
        async with self._provider_load_locks[provider_name]:
            provider = self._providers.get(provider_name)
            if provider is not None:
                return provider
            try:
                provider = await self._factories[provider_name]()
            except Exception as exc:
                raise ProviderCallError(provider_name, "could not be loaded") from exc
            self._providers[provider_name] = provider
            return provider

    def _record(self, provider_name: str, start: float, *, succeeded: bool) -> None:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        peak_memory = int(usage.ru_maxrss)
        if not _is_macos():
            peak_memory *= 1024
        self._measurements.append(
            InferenceMeasurement(
                provider_name=provider_name,
                latency_ms=(time.perf_counter() - start) * 1000,
                process_peak_memory_bytes=peak_memory,
                succeeded=succeeded,
            )
        )


def _is_macos() -> bool:
    """Return whether ``ru_maxrss`` is reported in bytes (macOS convention)."""
    import sys

    return sys.platform == "darwin"
