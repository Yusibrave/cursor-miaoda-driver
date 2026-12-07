---
name: cursor-miaoda-driver
description: 在 Cursor 中接管、开发、诊断、发布和验收飞书妙搭（Miaoda/Spark）应用，并把 Cursor 产出的设计稿、HTML 页面、原型或 deck 推送到妙搭拿到可分享链接。用户提到妙搭/Miaoda/Spark、*.aiforce.cloud、把设计推到妙搭、发布 HTML 页面、上线妙搭应用或排查妙搭线上问题时使用。先读项目事实，只在需要时渐进加载 lark-apps / lark-shared / lark-base 资料。
---

# Cursor 驱动飞书妙搭

本 Skill 是 Cursor 里的妙搭交付编排层：命令和平台事实以当前安装的 `lark-apps` 与 `lark-cli apps +<cmd> --help` 为准；本 Skill 负责判断走哪条路、按什么顺序做、什么证据才算完成。

## 1. 渐进加载

先读项目 `AGENTS.md`、`.cursor/rules/`、`.spark/meta.json` 和与需求直接相关的代码，再决定是否加载外部资料。

| 触发事实 | 额外读取 |
| --- | --- |
| 任何 Cursor 工具名不确定（提问、生图、子代理、浏览器） | [Cursor 工具映射](references/cursor-harness.md) |
| 把设计稿、HTML、原型、deck 推到妙搭 | [设计推送流程](references/design-push.md) |
| 登录、scope、`exit 10`、身份异常 | `lark-shared` 技能 |
| Base 表、字段、表单、记录、workflow | `lark-base` 技能 |
| 应用数据库、环境、迁移 | [数据库治理](references/database-governance.md) |
| 发布命令或参数仍需确认 | `lark-apps` 对应 reference 或精确 `--help` |
| 新建应用、选应用类型、云端会话、协作者 | [创建路径与协作](references/creation-and-collaboration.md) |
| 只读看懂别人的应用或 `/page/` 链接源码 | `+export`（不建工作区、不配凭证）；要继续开发才 `+init` |
| 查或开数据库 | `+features` / `+feature-enable --feature database`（开启前确认） |
| 删除应用 | `+delete`：先 `+get` 展示名称和 `app_id`，说明后果，用户明确确认后才执行 |

找技能的顺序：项目 `.agents/skills/`、`.cursor/skills/`，用户 `~/.cursor/skills/`、`~/.agents/skills/`。`lark-cli update` 安装的全局 `lark-apps` 可能只有 `SKILL.md`；reference 缺失时用 CLI 内嵌版本兜底：`lark-cli skills read lark-apps references/<file>.md`。`creative-design/` 两处都可能没有，此时按 [设计推送流程](references/design-push.md) 的最小流程执行。

缺少 CLI、user 身份、权限或源码时，说明真实缺口并停下，不做推测性修改。

## 2. 建立当前事实

1. 按「用户链接或 `app_id` → `.spark/meta.json` → `lark-cli apps +list --keyword`」解析唯一应用；`app_` 才是妙搭应用 ID，`cli_` 是飞书开放平台应用 ID，绝不能传给 `apps +*`。`/page/<token>` 链接用 `+get --app-id <token>` 换出 `app_id`。
2. 确认 `lark-cli auth status` 的 user 身份可用；妙搭命令统一 `--as user`。user 缺失时执行 `lark-cli auth login --domain apps`，把验证链接交给用户，不要短超时反复重试。
3. 区分五种状态：云端草稿、云端已提交、本地工作树、远端 `sprint/default`、线上 release。
4. 发现用户改动、未提交文件或远端新提交时先比较影响；禁止自动覆盖、stash 重叠改动、force-push。
5. 沿用原应用的数据、权限、链接和发布历史；只有用户明确要独立 Demo、重建或对照实验时才 `+create`。
6. 单写入者：同一阶段只让妙搭云端 Agent 或 Cursor 中的一方改代码，切换前 commit、push、fetch 并比较 commit。
7. `lark-cli` 返回里出现 `_notice.update` 且 `current` 与 `latest` 不同时，当次回复告诉用户当前版本、最新版本和升级命令 `lark-cli update`。不要自行升级。升级 CLI 不会刷新项目 `.agents/skills/` 里手工复制的 lark 技能，一并说明。

## 3. 选择交付路径

| 当前目标 | 默认路径 |
| --- | --- |
| 纯静态展示（无 JS 交互）：设计稿、mockup、线框图、落地页、海报、deck、静态仪表盘 | `html`（创意模式），见 [设计推送流程](references/design-push.md) |
| 有 JS 交互但不存数据：可交互原型、SPA、表单校验、动态计算、调外部 API | `frontend`（用户没提数据库时默认它，不默认 `full_stack`） |
| 登录、数据库、增删改查、多人协作，Cursor 持续维护 | `full_stack` 本地开发；创建后用 `+features` 确认数据库已开启 |
| 用户明确要妙搭云端 Agent 生成 | 云端会话 |
| 单表维护、一次性表单 | 优先 Base 视图或表单 |
| 一线要「只看我的」、即时结果、服务端权限、多表闭环 | Base 做底座，妙搭做入口 |

先判「要不要把数据存到服务端」，再判「纯展示还是有交互」。新建 `frontend` / `full_stack` 且用户没说由谁写代码时，用 `AskQuestion` 问一次「Cursor 本地开发」还是「妙搭云端生成」，选定前不 `+init` / `+session-create`。

## 4. 最小验收契约

1. 把目标写成「谁在什么时点做什么，系统立即产生什么结果」。
2. 列出新增或修改的页面、必须展示的信息、用户动作、目标访问范围和最终交付状态（本地 / 已推送 / 已发布 / 可交付）。
3. 标出数据权威来源、人工输入、自动计算和角色权限；用户没给的 SLA、公开性、角色范围只记为待确认假设。
4. 入口、链接或锚点可能受影响时，先导出修改前的链接清单做基线。

## 5. 维护层

| 内容 | 维护层 |
| --- | --- |
| 页面结构、样式、交互、路由、链接 | 本地代码 + Git |
| 运营持续更新的内容与中小型业务记录 | 一个 Base 内按对象分表，见 [数据与 Base 闭环](references/data-and-base-architecture.md) |
| 大明细、复杂查询、事务 | 妙搭应用数据库 |
| 图片、字体、音视频 | `+file-upload` 后引用远端 URL，不进 Git、不 base64 内联 |
| 协作者与协作设置、链接分享 | `+member-*` / `+member-settings-*`（高风险写，先 `--dry-run`，确认后 `--yes`） |
| 应用内业务角色、自动化 | `+role-*`、`+automation-*` |

## 6. 实施

1. 只改当前需求相关文件；保留用户工作树和未跟踪文件。
2. 本地全栈先读真实代码和仓库内 `.agents/skills/`（`+init` 后必读 `plugin-guide`），按仓库命令开发、测试。
3. 云端会话按 `next_poll_after_ms` 轮询；`latest_turn.status=completed` 只代表生成结束，不是已发布。
4. Base 或数据库写入后独立回读，前端 toast 不算数据证据。
5. 当前用户的读写在服务端校验身份、记录归属和字段白名单，按业务唯一键做幂等，见 [访问与安全](references/access-and-security.md)。
6. 应用运行时代码不得调用 `lark-cli`；`lark-cli` 只用于开发期的平台核验和变更。

## 7. 发布与验证

推荐用本 Skill 自带脚本一次完成「commit → push `sprint/default` → `+release-create` → 用同一个 `release_id` 轮询 `+release-get` → 回读 access scope」：

```bash
python <skill_dir>/scripts/miaoda_push.py --repo <应用仓库目录> --message "feat: ..." --dry-run
python <skill_dir>/scripts/miaoda_push.py --repo <应用仓库目录> --message "feat: ..."
```

`<skill_dir>` 是本文件所在目录（通常是 `~/.cursor/skills/cursor-miaoda-driver`）。脚本输出 JSON：`release_id`、`status`、`online_url`、`access_scope`；git 认证失败时自动 `+git-credential-init` 后重试一次，非 fast-forward 时停下报告，绝不 force-push。

1. 发布属于高影响动作：用户没说「发布 / 上线 / 推上去 / 给我链接」时，先停在 `--dry-run` 并确认。
2. 发布前按风险跑类型检查、构建；用 Cursor 浏览器工具实际打开桌面端和移动端关键路径。
3. 只有本轮 `+release-get status=finished` 返回的 `online_url` 才能说「已发布」。`+list is_published=true` 不算。
4. 发布后回读 access scope；`online_url` 默认可能只对创建者可见。扩大到全员或公网前说明影响并确认。创意模式（html）应用不支持 `+access-scope-*`（40002），谁能打开由 `+member-settings-get` 的 `link_share`（`closed` / `tenant-readable` / `tenant-editable` / `anyone-readable`）和协作者决定，脚本会自动改查它。
5. 线上异常按「版本与访问范围 → 日志 → Trace → 指标 → 数据库 → 代码」只读收敛，见 [质量、发布与可观测](references/qa-release-and-observability.md)；平台异常看 [失败模式与恢复](references/failure-patterns.md)。

## 完成口径

- 本地完成：目标行为和必要工程检查通过。
- 已推送：远端 `sprint/default` 包含目标 commit。
- 云端生成完成：目标 turn completed，发布状态单独说明。
- 已发布：同一 `release_id` 为 finished，线上内容对应目标 commit。
- 可交付使用：线上关键路径、数据落点、身份权限和目标访问范围都已验证。

最终回复给出 app、commit、release_id、线上链接、访问范围、验证证据和剩余风险；不要用 commit、push 或 toast 冒充上线。
