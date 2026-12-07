# 创建路径与协作

## 1. 应用类型和开发方式分开判断

先判「要不要把数据存到服务端」，再判「纯展示还是有交互」：

| 信号 | 应用类型 |
| --- | --- |
| 纯静态展示，给人「看」：设计稿、mockup、线框图、落地页、海报、deck、静态仪表盘 | `html`（创意模式） |
| 有 JS 交互但不存数据，给人「用」：可交互原型、SPA、表单校验、动态计算、调外部 API | `frontend`（用户没明确要数据库时默认它） |
| 登录、数据库、增删改查、报名投票存记录、多人协作 | `full_stack`；创建后 `+features` 看 `database.enabled`，为 false 时确认后 `+feature-enable --feature database` |

开发方式（Cursor 本地 vs 妙搭云端）只看「谁写代码」，与复杂度无关；`frontend` / `full_stack` 用户没表达偏好时用 `AskQuestion` 问一次。`frontend` 后来需要存数据时，先 `+features` 看能否开启数据库，不要重建应用。

先复用已有 `app_id`；只给名称时 `lark-cli apps +list --keyword "<名称>" --as user` 找候选，多个候选让用户选，不为省事新建同名应用。

## 2. HTML（创意模式）

流程见 [设计推送流程](design-push.md)。要点：

- 每个任务一个独立应用仓库；产物在仓库根目录，buildless。
- 发布和全栈一样走 `sprint/default` + `+release-create` + `+release-get`。
- 页面需要真实交互逻辑时用 `frontend`；需要登录、服务端数据或多人状态时用 `full_stack`，不要在静态页里硬塞。
- 只想看懂别人分享的应用或 `/page/` 链接的源码时用 `+export`（`/page/` 直接传 `--meta-token`），不 `+init`、不配凭证。

## 3. 本地全栈

1. 用预期所有者的 user 身份 `+create --app-type full_stack`，记下 `app_id`。
2. `+init --dir <目录>` 拉仓库；读仓库 `AGENTS.md`、`.agents/skills/`（尤其 `plugin-guide`）。
3. 按仓库脚手架 `npm install`、`npm run dev`，用真实数据契约开发前端、服务端和数据库。
4. 跑仓库的检查命令，只提交本任务文件，推送 `sprint/default`。
5. 用户要上线时发起一次 release，并用同一个 `release_id` 轮询到终态。

接管已有应用时，先比较本地 HEAD、远端 `sprint/default`、`main`、最近 release 和工作树；远端领先或有重叠改动时先看 diff。

## 4. 云端会话

仅在用户选择云端 Agent 时使用：`+session-create` → `+chat` → `+session-get`。

1. 把用户原话目标、约束和验收动作发给云端 Agent，不编造业务实体。
2. 按返回的 `next_poll_after_ms` 轮询；首次初始化明显慢于增量修改，不提前判失败、不重复发消息。
3. 需要进度时用 `+session-messages-list --turn-id` 读本轮增量，简述真实进展。
4. `completed` 只代表本轮生成结束；要可分享结果还需发布和访问范围验收。
5. `failed` / `cancelled` 时转述证据，由用户决定重试或改本地开发。

## 5. 单写入者与切换

1. 云端 Agent 生成期间，Cursor 不改同一仓库。
2. 切到 Cursor 前确认云端修改已形成远端提交；`git fetch` 后比较本地、`sprint/default` 和线上版本。
3. Cursor 推送后通知协作者重新打开预览，避免旧服务显示缓存代码。
4. 发布前确认待发布 commit 与验收版本一致。

## 6. 预览不更新

依次排查：已保存并推送到目标分支 → 双方打开的是同一个 `app_id` → 没有仍在运行的云端轮次 → 重新打开预览并刷新 → 仍不行再重启开发服务 → 用页面标记或资源哈希确认对应 commit → 远端有新提交时重新比较 diff。

## 7. 协作者与平台配置边界

| 要管什么 | 命令 |
| --- | --- |
| 谁能打开运行中的应用（frontend / full_stack） | `+access-scope-get` / `+access-scope-set` |
| 开发协作者、链接分享、外部访问、评论权限 | `+member-list/add/update/remove`、`+member-settings-get/set` |
| 应用内业务角色 | `+role-*` |
| 自动化触发器 | `+automation-*` |

- `+member-list`、`+member-settings-get` 只读；其余 `+member-*` 是高风险写：先 `--dry-run` 核对目标和请求体，用户确认具体对象和影响后再加 `--yes`。批量移除成员不能从「直接做」推导出确认。
- 添加成员必须显式给外部 ID 类型：用户 `--member-type openid --member-id ou_...`，群 `openchat` + `oc_...`，部门 `opendepartmentid` + `od-...`；不猜类型、不传内部数字 ID。
- 删除应用用 `+delete --confirm-name <名称> --yes`，属于不可逆底线操作：先 `+get` 给用户看名称和 `app_id`，说明可能进回收站也可能永久删除，用户明确确认这一个应用后才执行。
