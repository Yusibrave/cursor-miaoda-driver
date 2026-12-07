# 失败模式与恢复

运行时事实以当前 CLI help、`lark-apps` 技能和目标应用为准；本表用于决定先查什么。

| 现象 | 常见原因 | 恢复方式 |
| --- | --- | --- |
| `apps +*` 报未登录或 `exit 10` | user 身份缺失或缺 `apps` scope | `lark-cli auth login --domain apps`，把链接交给用户；只恢复原操作，不扩大任务 |
| 命令报 app 不存在 | 把 `cli_` 飞书应用 ID 当成了 `app_` | 从链接、`.spark/meta.json` 或 `+list` 重新解析 `app_id` |
| `git push` 401 / 403 / credential helper 缺失 | Git 凭证过期 | `+git-credential-init --app-id <app_id> --as user` 后重试一次；仍失败就停下报告，不换路、不拼 token |
| Windows 上刷新凭证后 clone / push 仍 Authentication failed | 系统级 `credential.helper=manager`（Git Credential Manager）排在 lark-cli 的 URL 级 helper 前面，返回了旧凭证 | 只对该仓库 URL 重置 helper 列表：先加空值再加 lark-cli helper（见 [Cursor 工具映射](cursor-harness.md)）；不要在弹出的凭证窗口里填 GitHub 或其他账号 |
| 刚 `+release-create` 后 `+release-get` 报 release_id 无效 | 新 release 短时间内还查不到 | 用同一 ID 继续轮询，连续失败多次再报告；不重复发起 release |
| `git push` 非 fast-forward | 云端或协作者有新提交 | `git pull --rebase origin sprint/default`，解决冲突再推；绝不 force-push |
| `+release-create` 失败提示分支 | 推到了 `sprint/default` 以外的分支 | 把提交推到 `sprint/default` 再发布 |
| 发布 finished 但页面是旧的 | 本地改动没 commit / push，release 用的是远端分支 | 对齐本地 HEAD、远端 `sprint/default` 与 release `commit_id`，重新发布 |
| 轮询超过 5 分钟仍 publishing | 平台排队或部署慢 | 报告 `release_id` 和状态，稍后用同一 ID 再查；不重复发起 release |
| 发布成功但同事打不开 | access scope 仍只对创建者可见 | 回读 scope，按授权调整后用目标身份复验 |
| `+access-scope-get` 报 40002「创意模式应用不支持查询可用范围」 | html 应用的可见范围不走 access scope 接口 | 改查 `+member-settings-get` 的 `link_share`；需要调整时 dry-run `+member-settings-set --link-share` 并确认，再请目标访问者实际打开验证 |
| 可交互原型发成 html 后交互逻辑不符合预期 | 应用类型选错：html 面向纯静态展示 | 有 JS 交互、不存数据的用 `frontend`；新建前先按「存不存数据 → 展示还是交互」判断 |
| 全局 `lark-apps` 技能里找不到 reference 或 `creative-design/` | `lark-cli update` 只装了 `SKILL.md` | 用 `lark-cli skills read lark-apps references/<file>.md`；设计流程按本 Skill 的 `design-push.md` |
| PowerShell 报 `NativeCommandError` 但命令其实成功 | node 包装脚本写了 stderr | 以输出 JSON 的 `ok` 字段判断，不只看退出码 |
| `--file` / `--path` 报路径错误 | 传了绝对路径 | 切到应用仓库，用相对路径 |
| 页面图片在线上 404 | 引用了本地路径或跨应用复用了文件链接 | `+file-upload` 到当前应用，用返回的远端 URL |
| React 页面白屏 | Babel / React script 路径错误，或 `createRoot` 挂载点不存在 | 本地浏览器看控制台，修正 script 和挂载元素 |
| 云端 turn completed 但线上是旧版 | completed 只表示生成结束 | 确认云端提交已到远端，再 release 并轮询到 finished |
| 云端 session 长时间 running | 首次初始化比增量修改慢很多 | 按 `next_poll_after_ms` 等待，不提前判失败或重复发消息 |
| 列表为空 | 查错环境、schema 漂移、服务端过滤身份错误 | 明确 dev / online，查表结构和样例，再核对过滤逻辑 |
| 多语句 SQL 失败后重跑出现重复 | 前序语句已独立提交 | 按错误位置只执行剩余语句 |
| 只生成了第一条任务 | workflow 没 Loop，或取了集合第一项 | 改为 Loop，至少三条模板验收 |
| 重复提交产生多条记录 | 直接新增，没有业务唯一键 | 按业务键 upsert，并验证部分失败后的重试 |
| 改版后链接丢失 | 重构替换了 href、锚点或点击元素 | 对比修改前、本地、线上链接清单并恢复 |

## 使用原则

1. 先做最小只读检查或隔离实验，再决定改哪一层。
2. 用 commit、release、日志、Trace、指标、schema、记录回读或访问矩阵证明原因。
3. 平台受限时优先删减流程和中间状态，不堆补丁。
4. 日常交付不自动修改本 Skill；只有可跨项目复用、证据充分的经验才提 PR 写回。
