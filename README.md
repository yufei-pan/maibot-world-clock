# 世界时钟（World Clock）

MaiBot 插件：在 Maisaka **规划器**与**回复器**向 LLM 发请求前，把 Host 注入的无时区时间提示改写为带 IANA 与缩写的本地 / 世界时间块。

## 效果示例

Host 原文：

```text
时间：2026-07-28 23:24:00
```

插件改写后（本地为 `America/Los_Angeles` 时）：

```text
本地时间：
- America/Los_Angeles (PDT): 2026-07-28 23:24:00
世界时间：
- Asia/Shanghai (CST): 2026-07-29 14:24:00
- UTC (UTC): 2026-07-29 06:24:00
```

规划器：改写时会**读取原消息里的墙钟时间**（含跨日边界的历史时间戳），不会用“现在”覆盖历史时间。

回复器：Host 在回复模板中间写了一行 `当前时间：…`，插件在原位把这一行换成同样的时间块。

Host 的墙钟时间按进程时区解释，再换算到 `clock.primary_timezone` 与世界时区，两者不必相同。聊天记录里每条消息的时间是 Host 写的，始终按进程时区：`clock.primary_timezone` 填了别的时区时，请把进程时区也加进 `clock.world_timezones`，否则麦麦会把消息的早晚算错几个小时。

## 安装

1. 将本仓库放到 `MaiBot/plugins/maibot-world-clock/`（或从工作区 sibling 目录符号链接进去）。
2. 重启 Host，或在 WebUI 加载插件。
3. 首次加载会从 `config.default.toml` 生成运行期 `config.toml`。

```bash
ln -s ../../maibot-world-clock MaiBot/plugins/maibot-world-clock
```

## 配置

见 `config.default.toml`：

| 字段 | 默认 | 说明 |
|---|---|---|
| `plugin.enabled` | `true` | 总开关 |
| `clock.primary_timezone` | （空） | 本地时区覆盖；空则用进程时区（`TZ` 或 `/etc/localtime`）。进程时区没有 IANA 名时（如 `TZ=CST-8`）显示为 `UTC+08:00 (CST)` |
| `clock.world_timezones` | `Asia/Shanghai`, `UTC` | 世界时区列表；与本地相同的项会去掉 |
| `clock.mode` | `replace` | `replace` 改写 Host 字符串；`append` 保留 Host 原文，只追加时间块 |
| `clock.on_no_match` | `warn_and_append` | `replace` 未匹配时：警告并追加 / 仅警告 / 抛错 |

无效 IANA 名会在配置校验阶段直接失败，不会静默跳过。

若 Host 将来改了时间文案导致 `replace` 匹配失败，可把 `mode` 改为 `append` 继续使用。

## Hook

- `maisaka.planner.before_request` — 匹配整段 `时间：YYYY-MM-DD HH:MM:SS`
- `maisaka.replyer.before_model_request` — 匹配独占一行的 `当前时间：YYYY-MM-DD HH:MM:SS`；聊天内容里也可能有这样的行，只认最近一分钟内最晚的一行（Host 刚写下的那行）

## 测试

```bash
cd maibot-world-clock
PYTHONPATH=../maibot-plugin-sdk python -m pytest tests/ -v
PYTHONPATH=../maibot-plugin-sdk python tests/smoke_test.py
```

## 许可

MIT
