"""Model manager lifecycle, timeout, serialization and metric checks."""

import asyncio

import pytest
from app.services.multimodal.manager import ModelManager, ProviderCallError


class FakeProvider:
    def __init__(self, *, delay: float = 0) -> None:
        self.delay = delay
        self.active = 0
        self.max_active = 0
        self.unloaded = False

    async def run(self, request: str) -> str:
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        try:
            await asyncio.sleep(self.delay)
            return request.upper()
        finally:
            self.active -= 1

    async def unload(self) -> None:
        self.unloaded = True


def test_provider_load_is_lazy_and_unload_is_repeatable() -> None:
    async def scenario() -> None:
        manager = ModelManager()
        loads = 0
        provider = FakeProvider()

        async def factory() -> FakeProvider:
            nonlocal loads
            loads += 1
            return provider

        manager.register("fake", factory)
        assert loads == 0
        assert await manager.invoke("fake", "run", "hello") == "HELLO"
        assert loads == 1
        assert manager.loaded_providers == ("fake",)
        await manager.unload("fake")
        await manager.unload("fake")
        assert provider.unloaded is True
        assert manager.loaded_providers == ()

    asyncio.run(scenario())


def test_inference_is_serialized_and_records_resource_metrics() -> None:
    async def scenario() -> None:
        manager = ModelManager()
        provider = FakeProvider(delay=0.01)

        async def factory() -> FakeProvider:
            return provider

        manager.register("fake", factory)
        results = await asyncio.gather(
            manager.invoke("fake", "run", "one"),
            manager.invoke("fake", "run", "two"),
        )
        assert results == ["ONE", "TWO"]
        assert provider.max_active == 1
        assert len(manager.measurements) == 2
        assert all(measurement.succeeded for measurement in manager.measurements)
        assert all(
            measurement.process_peak_memory_bytes > 0 for measurement in manager.measurements
        )

    asyncio.run(scenario())


def test_timeout_is_sanitized_and_recorded() -> None:
    async def scenario() -> None:
        manager = ModelManager(default_timeout_seconds=0.01)

        async def factory() -> FakeProvider:
            return FakeProvider(delay=0.05)

        manager.register("fake", factory)
        with pytest.raises(ProviderCallError, match="timed out"):
            await manager.invoke("fake", "run", "synthetic patient content")
        assert manager.measurements[0].succeeded is False

    asyncio.run(scenario())


def test_unknown_provider_fails_without_exposing_request() -> None:
    manager = ModelManager()

    with pytest.raises(ProviderCallError, match="not configured") as error:
        asyncio.run(manager.invoke("missing", "run", "secret synthetic text"))

    assert "secret synthetic text" not in str(error.value)
