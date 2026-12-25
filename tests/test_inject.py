"""planner / replyer 消息注入单测。"""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock
from zoneinfo import ZoneInfo

import pytest

PLUGIN_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_DIR))

import plugin as world_clock  # noqa: E402

apply_planner_messages = world_clock.apply_planner_messages
apply_replyer_messages = world_clock.apply_replyer_messages

PRIMARY = "America/Los_Angeles"
WORLD = ["Asia/Shanghai", "UTC"]


def test_planner_replace_preserves_historic_instant() -> None:
    messages = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "时间：2026-07-20 10:00:00"},
        {"role": "user", "content": "时间：2026-07-28 23:24:00"},
    ]
    frozen_now = datetime(2099, 1, 1, 0, 0, 0, tzinfo=ZoneInfo(PRIMARY))
    out, warn = apply_planner_messages(
        messages,
        primary=PRIMARY,
        world=WORLD,
        mode="replace",
        on_no_match="warn_only",
        now=frozen_now,
    )
    assert warn is None
    assert "2026-07-20 10:00:00" in out[1]["content"]
    assert "2099" not in out[1]["content"]
    assert "2026-07-28 23:24:00" in out[2]["content"]
    assert out[1]["content"].startswith("本地时间：")


def test_planner_append_leaves_host_and_adds_now() -> None:
    messages = [{"role": "user", "content": "时间：2026-07-28 23:24:00"}]
    frozen_now = datetime(2026, 7, 28, 23, 30, 0, tzinfo=ZoneInfo(PRIMARY))
    out, _ = apply_planner_messages(
        messages,
        primary=PRIMARY,
        world=WORLD,
        mode="append",
        on_no_match="warn_only",
        now=frozen_now,
    )
    assert out[0]["content"] == "时间：2026-07-28 23:24:00"
    assert out[-1]["content"].startswith("本地时间：")
    assert "23:30:00" in out[-1]["content"]


def test_planner_replace_no_match_warn_and_append() -> None:
    messages = [{"role": "user", "content": "hello"}]
    frozen_now = datetime(2026, 7, 28, 23, 30, 0, tzinfo=ZoneInfo(PRIMARY))
    out, warn = apply_planner_messages(
        messages,
        primary=PRIMARY,
        world=WORLD,
        mode="replace",
        on_no_match="warn_and_append",
        now=frozen_now,
    )
    assert warn is not None
    assert out[-1]["content"].startswith("本地时间：")


def test_planner_replace_no_match_warn_only() -> None:
    messages = [{"role": "user", "content": "hello"}]
    out, warn = apply_planner_messages(
        messages,
        primary=PRIMARY,
        world=WORLD,
        mode="replace",
        on_no_match="warn_only",
        now=datetime(2026, 7, 28, 23, 30, 0, tzinfo=ZoneInfo(PRIMARY)),
    )
    assert warn is not None
    assert len(out) == 1
    assert out[0]["content"] == "hello"


def test_planner_replace_no_match_error() -> None:
    with pytest.raises(RuntimeError, match="未匹配"):
        apply_planner_messages(
            [{"role": "user", "content": "hello"}],
            primary=PRIMARY,
            world=WORLD,
            mode="replace",
            on_no_match="error",
        )


def test_replyer_replace_keeps_trailing_sections() -> None:
    content = "当前时间：2026-07-28 23:24:00\n\n目标消息：你好"
    messages = [{"role": "user", "content": content}]
    out, _ = apply_replyer_messages(
        messages,
        primary=PRIMARY,
        world=WORLD,
        mode="replace",
        on_no_match="warn_only",
        now=datetime(2026, 7, 28, 23, 24, 1, tzinfo=ZoneInfo(PRIMARY)),
    )
    assert out[0]["content"].startswith("本地时间：")
    assert out[0]["content"].endswith("目标消息：你好")
    assert "当前时间：" not in out[0]["content"]
    assert "2099" not in out[0]["content"]


def test_replyer_append_extends_current_time_message() -> None:
    content = "当前时间：2026-07-28 23:30:00\n\n目标消息：你好"
    frozen_now = datetime(2026, 7, 28, 23, 30, 0, tzinfo=ZoneInfo(PRIMARY))
    out, _ = apply_replyer_messages(
        [{"role": "user", "content": content}],
        primary=PRIMARY,
        world=WORLD,
        mode="append",
        on_no_match="warn_only",
        now=frozen_now,
    )
    assert len(out) == 1
    assert out[0]["content"].startswith("当前时间：2026-07-28 23:30:00\n本地时间：")
    assert out[0]["content"].endswith("\n\n目标消息：你好")
    assert "23:30:00" in out[0]["content"]


def test_planner_hook_rewrites_maibot_1_2_item_without_losing_metadata() -> None:
    """1.2 Item 改写只替换目标文本，保留 meta 与非文本 part。"""
    plugin = world_clock.WorldClockPlugin()
    plugin._settings = world_clock.ClockSettings(
        enabled=True,
        primary_timezone=PRIMARY,
        world_timezones=tuple(WORLD),
        mode="replace",
        on_no_match="warn_only",
    )
    plugin._set_context(MagicMock(logger=MagicMock()))
    meta = {
        "item_id": "user-1",
        "logical_turn_id": "turn-1",
        "timestamp": "2026-08-19T12:00:00-07:00",
    }
    image_part = {"type": "image", "image_format": "png", "image_base64": "unchanged"}

    result = asyncio.run(
        plugin.on_planner_before_request(
            items=[
                {
                    "item_type": "UserMessageItem",
                    "meta": meta,
                    "parts": [
                        {"type": "text", "text": "时间：2026-07-28 23:24:00"},
                        image_part,
                    ],
                }
            ],
            item_schema_version=1,
            session_id="stream-1",
        )
    )

    item = result["modified_kwargs"]["items"][0]
    assert item["meta"] == meta
    assert item["parts"][1] == image_part
    assert item["parts"][0]["text"].startswith("本地时间：")
    assert "2026-07-28 23:24:00" in item["parts"][0]["text"]


def test_replyer_hook_appends_clock_to_maibot_1_2_text_part() -> None:
    """replyer 的 Item 文本也应走现有 append 语义。"""
    host_line = f"当前时间：{datetime.now():%Y-%m-%d %H:%M:%S}"
    plugin = world_clock.WorldClockPlugin()
    plugin._settings = world_clock.ClockSettings(
        enabled=True,
        primary_timezone=PRIMARY,
        world_timezones=tuple(WORLD),
        mode="append",
        on_no_match="warn_only",
    )
    plugin._set_context(MagicMock(logger=MagicMock()))

    result = asyncio.run(
        plugin.on_replyer_before_model_request(
            items=[
                {
                    "item_type": "UserMessageItem",
                    "meta": {
                        "item_id": "user-1",
                        "logical_turn_id": None,
                        "timestamp": "2026-08-19T12:00:00-07:00",
                    },
                    "parts": [
                        {
                            "type": "text",
                            "text": f"{host_line}\n\n目标消息：你好",
                        }
                    ],
                }
            ],
            item_schema_version=1,
            session_id="stream-1",
        )
    )

    text = result["modified_kwargs"]["items"][0]["parts"][0]["text"]
    assert text.startswith(f"{host_line}\n本地时间：")
    assert text.endswith("\n\n目标消息：你好")


# --------------------------------------------------------------------------- #
# Host 的回复模板：时间行在文本中间，聊天内容里可能有一模一样格式的行
# --------------------------------------------------------------------------- #

# 只有占位符的先后照 MaiBot 的回复模板（v1.4.11 与 v1.5.0 相同），文字是这里自己写的。时间行独占一行，
# 群聊、私聊与追加回复的模板放在聊天记录后面，名字带 mai_replier 的三个放在前面
REPLY_TEMPLATES = {
    "time_after_the_chat": """\
{bot_name} 与 {sender_name} 的聊天：
{dialogue_prompt}

{time_block}
{extra_info_block}{expression_habits_block}
{reply_target_block}
{planner_reasoning}
{reply_guidance}
{reply_style}
该回复了：
""",
    "time_before_the_chat": """\
{extra_info_block}{expression_habits_block}

{bot_name} 与 {sender_name} 的聊天：
{time_block}
{dialogue_prompt}

{reply_target_block}
{planner_reasoning}
{reply_guidance}
{reply_style}
该回复了：
""",
}

NOW = datetime(2026, 7, 28, 23, 24, 1, tzinfo=ZoneInfo(PRIMARY))
HOST_LINE = "当前时间：2026-07-28 23:24:00"
BLOCK = world_clock.format_clock_block(NOW, PRIMARY, WORLD)
CHAT_LINES = [
    "当前时间：2026-07-28 23:23:40",  # 刚刚发的
    "当前时间：2026-07-28 23:25:00",  # 写了未来的时间
    "当前时间：2020-01-01 00:00:00",
    "当前时间：9999-99-99 99:99:99",
    "当前时间：不告诉你",
]
DIALOGUE = "\n".join(f"[23:23] 小明说：报时\n{line}" for line in CHAT_LINES)


def _fill(template: str, time_block: str = HOST_LINE) -> str:
    return template.format(
        bot_name="麦麦",
        sender_name="小明",
        dialogue_prompt=DIALOGUE,
        time_block=time_block,
        extra_info_block="",
        expression_habits_block="",
        reply_target_block=f"现在小明说的：报时\n{CHAT_LINES[0]} 引起了你的注意。",
        planner_reasoning=f"对话局面与关键事实：\n“小明发了：\n{CHAT_LINES[0]}\n”",
        reply_guidance="",
        reply_style="简短",
    )


def _reply_items(*texts: str) -> list[dict]:
    """与 Host 相同：一条 system、一条 user；启用视觉输入时 user 的文本被图片隔成多段。"""

    parts: list[dict] = []
    for text in texts:
        parts += [{"type": "text", "text": text}, {"type": "image", "image_format": "png", "image_base64": "x"}]
    return [
        {"item_type": "SystemMessageItem", "meta": {}, "parts": [{"type": "text", "text": "人设"}]},
        {"item_type": "UserMessageItem", "meta": {}, "parts": parts[:-1]},
    ]


def _apply_replyer(items: list[dict], *, mode: str = "replace", now: datetime = NOW) -> tuple[list[dict], str | None]:
    return world_clock.apply_replyer_items(
        items, primary=PRIMARY, world=WORLD, mode=mode, on_no_match="warn_and_append", now=now
    )


@pytest.mark.parametrize("name", REPLY_TEMPLATES)
def test_replyer_replaces_the_host_line_inside_the_template(name: str) -> None:
    out, warning = _apply_replyer(_reply_items(_fill(REPLY_TEMPLATES[name])))
    assert warning is None
    assert out == _reply_items(_fill(REPLY_TEMPLATES[name], BLOCK))


@pytest.mark.parametrize("name", REPLY_TEMPLATES)
def test_replyer_finds_the_host_line_between_images(name: str) -> None:
    def split(text: str) -> list[str]:
        return text.split("报时\n", 2)

    out, warning = _apply_replyer(_reply_items(*split(_fill(REPLY_TEMPLATES[name]))))
    assert warning is None
    assert out == _reply_items(*split(_fill(REPLY_TEMPLATES[name], BLOCK)))


def test_replyer_append_keeps_the_host_line_inside_the_template() -> None:
    template = REPLY_TEMPLATES["time_after_the_chat"]
    out, _ = _apply_replyer(_reply_items(_fill(template)), mode="append")
    assert out == _reply_items(_fill(template, f"{HOST_LINE}\n{BLOCK}"))


def test_replyer_leaves_chat_lines_alone_when_the_template_has_no_time() -> None:
    """自定义模板可以不写 {time_block}：聊天里的旧时间不是 Host 的。"""
    items = _reply_items("小明说：报时\n当前时间：2026-07-20 10:00:00\n该回复了：")
    out, warning = _apply_replyer(items)
    assert warning is not None
    assert out[:2] == items
    assert out[2]["parts"][0]["text"] == BLOCK


# --------------------------------------------------------------------------- #
# Host 的墙钟数字属于进程时区，与显示的时区无关
# --------------------------------------------------------------------------- #


def _apply_planner(text: str, *, primary: str | None, now: datetime = NOW) -> str:
    out, warning = apply_planner_messages(
        [{"role": "user", "content": text}],
        primary=primary,
        world=WORLD,
        mode="replace",
        on_no_match="warn_only",
        now=now,
    )
    assert warning is None
    return out[0]["content"]


def test_planner_reads_host_digits_in_the_process_zone(process_tz: Callable[[str], None]) -> None:
    process_tz("Asia/Shanghai")
    assert _apply_planner("时间：2026-07-29 14:24:01", primary=PRIMARY) == BLOCK


def test_replyer_reads_host_digits_in_the_process_zone(process_tz: Callable[[str], None]) -> None:
    process_tz("Asia/Shanghai")
    template = REPLY_TEMPLATES["time_after_the_chat"]
    out, warning = _apply_replyer(_reply_items(_fill(template, "当前时间：2026-07-29 14:24:00")))
    assert warning is None
    assert out == _reply_items(_fill(template, BLOCK))


@pytest.mark.parametrize("tz", ["CST-8", ":CST-8"])
def test_posix_tz_shows_the_process_zone_by_its_offset(tz: str, process_tz: Callable[[str], None]) -> None:
    process_tz(tz)
    primary = world_clock.resolve_primary_timezone(None)
    assert _apply_planner("时间：2026-07-29 14:24:01", primary=primary) == (
        "本地时间：\n- UTC+08:00 (CST): 2026-07-29 14:24:01\n"
        "世界时间：\n- Asia/Shanghai (CST): 2026-07-29 14:24:01\n- UTC (UTC): 2026-07-29 06:24:01"
    )


def test_tz_with_a_colon_is_the_same_zone(process_tz: Callable[[str], None]) -> None:
    process_tz(":Asia/Tokyo")
    primary = world_clock.resolve_primary_timezone(None)
    assert _apply_planner("时间：2026-07-29 15:24:01", primary=primary).startswith(
        "本地时间：\n- Asia/Tokyo (JST): 2026-07-29 15:24:01\n世界时间：\n- Asia/Shanghai (CST): 2026-07-29 14:24:01"
    )


@pytest.mark.parametrize(
    ("utc_hour", "abbreviation"),
    [(8, "PDT"), (9, "PST")],  # 2026-11-01 拨回：01:30 先后出现两次
)
def test_the_hour_that_comes_twice_shows_the_real_instant(utc_hour: int, abbreviation: str) -> None:
    now = datetime(2026, 11, 1, utc_hour, 30, 5, tzinfo=timezone.utc)
    assert _apply_planner("时间：2026-11-01 01:30:04", primary=PRIMARY, now=now) == (
        f"本地时间：\n- America/Los_Angeles ({abbreviation}): 2026-11-01 01:30:04\n"
        f"世界时间：\n- Asia/Shanghai (CST): 2026-11-01 {utc_hour + 8}:30:04\n- UTC (UTC): 2026-11-01 0{utc_hour}:30:04"
    )

    template = REPLY_TEMPLATES["time_after_the_chat"]
    out, warning = _apply_replyer(_reply_items(_fill(template, "当前时间：2026-11-01 01:30:04")), now=now)
    assert warning is None
    assert out == _reply_items(_fill(template, world_clock.format_clock_block(now, PRIMARY, WORLD)))
