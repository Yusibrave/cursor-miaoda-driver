# Changelog

## 0.1.2 - 2026-12-07

- `lark-cli` 返回 `_notice.update` 且版本不同时，当次回复告知当前版本和最新版本，不自行升级。

## 0.1.1 - 2026-12-07

同步 lark-cli 1.0.100 / 新版 `lark-apps`：

- 应用类型改为三类：纯静态展示 `html`，有交互不存数据 `frontend`（默认），要登录或数据库 `full_stack`；可交互原型不再归入 `html`。
- 协作者与链接分享改用 `+member-*` / `+member-settings-*`，不再写「只能在网页配置」。
- 创意模式应用的可见范围：`miaoda_push.py` 在 `+access-scope-get` 返回 40002 时自动改查 `+member-settings-get`，输出 `link_share`。
- 路由补充 `+export`（只读源码快照）、`+features` / `+feature-enable`（数据库）、`+delete`（删除应用，需明确确认）。
- 说明全局 `lark-apps` 可能只有 `SKILL.md`，reference 用 `lark-cli skills read` 兜底。

## 0.1.0 - 2026-12-07

- 首个版本：Cursor 版妙搭交付 Skill（`SKILL.md` + 8 篇参考资料），思路借鉴 codex-miaoda-driver。
- 新增 Cursor 工具映射（`cursor-harness.md`）和设计推送流程（`design-push.md`）。
- 新增 `miaoda_push.py`：commit、推送 `sprint/default`、release 轮询、访问范围回读、凭证刷新重试、敏感文件拦截、dry-run。
- 新增 Windows / macOS / Linux 安装脚本、项目级 Cursor Rule 模板、契约检查与单元测试。
- 真机验证后修正：`+release-get` 偶发查不到新 release 时继续轮询；创意模式应用的可见范围标记为 `unsupported`；错误信息优先显示平台 `message`；补充 Windows Git Credential Manager 冲突的处理方法。
