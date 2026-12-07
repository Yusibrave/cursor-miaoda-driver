# 创建路径与协作

## 1. 应用类型和开发方式分开判断

| 信号 | 应用类型 | 开发方式 |
| --- | --- | --- |
| 设计稿、单页、deck、原型、仪表盘，无登录和持久化 | `html`（创意模式） | Cursor 本地产出，git + release 发布 |
| 登录、数据库、多人协作、增删改查、长期维护 | `full_stack` | 再问由谁写代码 |
| 用户把实现交给 Cursor、已有本地仓库 | `full_stack` | 本地开发 |
| 用户明确要妙搭云端 Agent 对话生成 | `full_stack` | 云端会话 |

开发方式只看「谁写代码」，与复杂度无关。用户没表达偏好时用 `AskQuestion` 问一次。

先复用已有 `app_id`；只给名称时 `lark-cli apps +list --keyword "<名称>" --as user` 找候选，多个候选让用户选，不为省事新建同名应用。

## 2. HTML（创意模式）

流程见 [设计推送流程](design-push.md)。要点：

- 每个任务一个独立应用仓库；产物在仓库根目录，buildless。
- 发布和全栈一样走 `sprint/default` + `+release-create` + `+release-get`。
- 页面后来需要登录、服务端数据或多人状态时，改为 `full_stack`，不要在静态页里硬塞。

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

## 7. 平台配置边界

代码、数据库、发布走 CLI 和 Git；所有者、协作者、平台角色成员和部分自动化在妙搭网页配置。access scope 只管谁能打开应用，不能替代应用内角色或开发协作权限。
