# Changelog

## 0.1.0 - 2026-12-07

- 首个版本：Cursor 版妙搭交付 Skill（`SKILL.md` + 8 篇参考资料），思路借鉴 codex-miaoda-driver。
- 新增 Cursor 工具映射（`cursor-harness.md`）和设计推送流程（`design-push.md`）。
- 新增 `miaoda_push.py`：commit、推送 `sprint/default`、release 轮询、访问范围回读、凭证刷新重试、敏感文件拦截、dry-run。
- 新增 Windows / macOS / Linux 安装脚本、项目级 Cursor Rule 模板、契约检查与单元测试。
- 真机验证后修正：`+release-get` 偶发查不到新 release 时继续轮询；创意模式应用的可见范围标记为 `unsupported`；错误信息优先显示平台 `message`；补充 Windows Git Credential Manager 冲突的处理方法。
