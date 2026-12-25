# Changelog

本文件记录 maibot-world-clock（世界时钟）的版本变更。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/)，
版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

## [0.1.2] - 2026-12-25

### 修复

- 回复器：Host 的「当前时间：」行在回复模板中间，旧版只认文本开头，结果每次回复都打警告，并把时间块另作一条消息追加在最后。现在在所有文本段里找到这一行并原位改写；聊天内容里格式相同的行不会被改动
- Host 写下的时间按**进程时区**解释后再换算。旧版按 `clock.primary_timezone` 解释，它与容器时区不同时所有时间都是错的
- `TZ` 带前缀冒号（`:Asia/Tokyo`）或写成文件路径时按系统规则解析；`TZ` 是 POSIX 串（`CST-8`）或 `/etc/localtime` 不是符号链接时，本地时间按进程时区显示为 `UTC+08:00 (CST)`，不再显示成别的时区或加载失败
- 夏令时结束那天重复的一小时里，当前时间显示真实的那一次

### 变更

- `append` 模式：时间块紧跟在回复模板的「当前时间：」行之后，不再追加在提示词末尾
- manifest 兼容上限改为实际验证过的范围：宿主 `max_version` **1.5.99**（以 1.4.11 与 1.5.0 的回复模板测试通过），SDK `max_version` **2.24.99**（SDK 2.24.0 上测试通过）。插件仓库审核不再接受「永远兼容」式的上限

## [0.1.1] - 2026-08-19

### 修复

- 兼容 MaiBot 1.2.0 的 Item-first planner / replyer Hook 载荷，同时保留旧版 `messages` 载荷支持

## [0.1.0] - 2026-07-29

### 新增

- 首次发布：把 Host 注入的无时区时间提示改写（或追加）为带 IANA 与缩写的本地 / 世界时间块
