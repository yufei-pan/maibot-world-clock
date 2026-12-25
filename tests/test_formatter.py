"""世界时钟格式化与时区解析单测。"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

PLUGIN_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_DIR))

import plugin as world_clock  # noqa: E402

dedupe_world_timezones = world_clock.dedupe_world_timezones
display_zone_name = world_clock.display_zone_name
format_clock_block = world_clock.format_clock_block
load_zone = world_clock.load_zone
normalize_zone_key = world_clock.normalize_zone_key
resolve_primary_timezone = world_clock.resolve_primary_timezone


def test_normalize_utc() -> None:
    assert normalize_zone_key("UTC") == "Etc/UTC"
    assert normalize_zone_key("Etc/UTC") == "Etc/UTC"
    assert display_zone_name("UTC") == "UTC"
    assert display_zone_name("Etc/UTC") == "UTC"


def test_dedupe_primary_out_of_world() -> None:
    assert dedupe_world_timezones("Asia/Shanghai", ["Asia/Shanghai", "UTC"]) == ["UTC"]
    assert dedupe_world_timezones("UTC", ["Asia/Shanghai", "Etc/UTC"]) == ["Asia/Shanghai"]


def test_format_block_with_world() -> None:
    instant = datetime(2026, 7, 28, 23, 24, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
    text = format_clock_block(instant, "America/Los_Angeles", ["Asia/Shanghai", "UTC"])
    assert text.startswith("本地时间：\n- America/Los_Angeles (PDT): 2026-07-28 23:24:00")
    assert "世界时间：\n- Asia/Shanghai (CST): 2026-07-29 14:24:00\n- UTC (UTC): 2026-07-29 06:24:00" in text


def test_format_omits_world_when_empty_after_dedupe() -> None:
    instant = datetime(2026, 7, 29, 14, 24, 0, tzinfo=ZoneInfo("Asia/Shanghai"))
    text = format_clock_block(instant, "Asia/Shanghai", ["Asia/Shanghai"])
    assert text == "本地时间：\n- Asia/Shanghai (CST): 2026-07-29 14:24:00"
    assert "世界时间" not in text


def test_dst_abbreviation_changes() -> None:
    winter = datetime(2026, 1, 15, 12, 0, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
    summer = datetime(2026, 7, 15, 12, 0, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
    assert "(PST)" in format_clock_block(winter, "America/Los_Angeles", [])
    assert "(PDT)" in format_clock_block(summer, "America/Los_Angeles", [])


def test_load_zone_rejects_bad() -> None:
    try:
        load_zone("Not/AZone")
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "Not/AZone" in str(exc)


def test_resolve_primary_from_override() -> None:
    assert resolve_primary_timezone("Europe/Berlin") == "Europe/Berlin"


def test_resolve_primary_from_tz_env() -> None:
    assert resolve_primary_timezone(None, environ={"TZ": "Asia/Tokyo"}) == "Asia/Tokyo"
    assert resolve_primary_timezone(None, environ={"TZ": ":Asia/Tokyo"}) == "Asia/Tokyo"


@pytest.fixture
def localtime(tmp_path: Path) -> Path:
    zoneinfo = tmp_path / "zoneinfo" / "America" / "Los_Angeles"
    zoneinfo.parent.mkdir(parents=True)
    zoneinfo.write_text("tzdata", encoding="utf-8")
    link = tmp_path / "localtime"
    link.symlink_to(zoneinfo)
    return link


def test_resolve_primary_from_localtime_symlink(localtime: Path) -> None:
    assert resolve_primary_timezone(None, environ={}, localtime_path=localtime) == "America/Los_Angeles"
    assert resolve_primary_timezone(None, environ={"TZ": f":{localtime}"}) == "America/Los_Angeles"
    # TZ 也可以直接写时区文件，它通常不是链接
    assert resolve_primary_timezone(None, environ={"TZ": str(localtime.resolve())}) == "America/Los_Angeles"


@pytest.mark.parametrize("tz", ["CST-8", ":CST-8", "<+08>-8", "PST8PDT,M3.2.0/2,M11.1.0/2"])
def test_posix_tz_has_no_iana_name_and_is_not_overruled_by_localtime(tz: str, localtime: Path) -> None:
    assert resolve_primary_timezone(None, environ={"TZ": tz}, localtime_path=localtime) is None


def test_localtime_as_a_plain_file_has_no_iana_name(tmp_path: Path) -> None:
    plain = tmp_path / "localtime"
    plain.write_text("tzdata", encoding="utf-8")
    assert resolve_primary_timezone(None, environ={}, localtime_path=plain) is None
