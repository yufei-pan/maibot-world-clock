from __future__ import annotations

import time
from collections.abc import Callable, Iterator

import pytest


@pytest.fixture
def process_tz(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[[str], None]]:
    """切换本进程的时区（Host 的墙钟数字按它写）。"""

    def _set(name: str) -> None:
        monkeypatch.setenv("TZ", name)
        time.tzset()

    yield _set
    monkeypatch.undo()
    time.tzset()


@pytest.fixture(autouse=True)
def _process_in_primary_zone(process_tz: Callable[[str], None]) -> None:
    process_tz("America/Los_Angeles")
