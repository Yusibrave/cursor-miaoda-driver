# 设计推送到妙搭

把 Cursor 里产出的设计稿、HTML 页面、deck、静态仪表盘推送到妙搭创意模式（html）应用，拿到可分享链接。带 JS 交互逻辑的可交互原型、SPA 用 `frontend` 应用类型（见 [创建路径与协作](creation-and-collaboration.md)），推送发布方式相同。

## 目录

- 前置检查
- 新建应用并初始化
- 产出设计
- 资源文件
- 推送与发布
- 更新已有设计
- 禁止事项

## 1. 前置检查

1. `lark-cli --version` 可用；`lark-cli auth status` 中 user 身份为 ready。缺失时 `lark-cli auth login --domain apps`，把验证链接交给用户等待授权。
2. `git --version` 可用。
3. 本机装了 `lark-apps` 技能时读 `creative-design/creative-design.md` 和对应媒介 reference（`hi-fi-design.md`、`make-a-deck.md`、`charts.md` 等），工具名按 [Cursor 工具映射](cursor-harness.md) 替换。没装时按本文最小流程执行，命令细节查 `lark-cli apps +<cmd> --help`。

## 2. 新建应用并初始化

每个设计任务是一个独立的妙搭 html 应用仓库，互不覆盖。

```bash
lark-cli apps +create --name "<应用名>" --app-type html --as user
lark-cli apps +init --app-id <app_id> --dir <任务目录> --as user
```

- `+create` 返回 `app_` 开头的 `app_id`；`+init` 会 clone 仓库并切到 `sprint/default`，HTML 类型不需要 `npm install`。
- `--dir` 目标已存在且非空时换目录；用户没给目录且未授权自行决定时先问。
- 已经在别处写好了产物：先 `+init`，`ls` 看模板结构，再把产物复制进仓库根目录。`--source-path` 在源目录不存在时会静默跳过，用后核对文件确实进了仓库。
- 用户给的是已有应用（`app_id`、`/app/` 或 `/page/` 链接、`.spark/meta.json`）时不 `+create`，直接 `+init` 或在已有仓库里继续。

## 3. 产出设计

- 创意模式是 buildless：源码即产物，`index.html` 放仓库根目录。
- React + Babel 方案：使用锁定版本的 script 标签，确认 `ReactDOM.createRoot` 的挂载元素存在。
- 承重决策（交付媒介、视觉方向、大体量交付的受众）推不出时用 `AskQuestion` 一次问齐；变体数量、文案、示例数据给合理默认直接做。
- 给幻灯片和屏幕加清晰标签，保留评论锚点，方便在妙搭里评论定位。
- 本地预览：直接打开 `index.html`，或在仓库内 `python -m http.server` 后用浏览器工具检查桌面与移动宽度。

## 4. 资源文件

图片、字体、音视频不进 Git、不引用本地路径、不 base64 内联：

```bash
lark-cli apps +file-upload --app-id <app_id> --file <相对路径> --as user
```

在代码里引用返回的远端 URL。链接按应用隔离，换应用要重新上传。

## 5. 推送与发布

推荐一条命令完成，先 dry-run 看计划：

```bash
python <skill_dir>/scripts/miaoda_push.py --repo <任务目录> --message "feat: 首版设计" --dry-run
python <skill_dir>/scripts/miaoda_push.py --repo <任务目录> --message "feat: 首版设计"
```

脚本按顺序执行：读取 `.spark/meta.json` 的 `app_id` → `git add -A` + commit（无改动则跳过）→ `git push origin sprint/default`（认证失败先 `+git-credential-init` 再重试一次）→ `+release-create` → 每 20 秒用同一个 `release_id` 轮询 `+release-get`，最长 300 秒（刚创建的 release 偶尔查不到，连续失败 3 次才报错）→ `+access-scope-get`。

手动等价命令：

```bash
git -C <任务目录> add -A
git -C <任务目录> commit -m "feat: ..."
git -C <任务目录> push origin sprint/default
lark-cli apps +release-create --app-id <app_id> --as user
lark-cli apps +release-get --app-id <app_id> --release-id <release_id> --as user
lark-cli apps +access-scope-get --app-id <app_id> --as user
```

结果判读：

| release 状态 | 处理 |
| --- | --- |
| `finished` | 交付 `online_url`；创意模式的开发态与发布态是同一个 `/page/<token>` 链接 |
| `publishing` 且超时 | 报告 `release_id` 与当前状态，稍后用同一 ID 继续查，不重复发起 |
| `failed` | 转述 `error_logs` 的步骤与原因；没有就只报状态，不编造 |

创意模式应用**不支持** `+access-scope-get` / `+access-scope-set`（平台返回错误码 40002）。`/page/<token>` 链接谁能打开由协作设置决定，脚本会自动改查 `+member-settings-get`，在 `access_scope` 里给出 `link_share`：

| `link_share` | 含义 |
| --- | --- |
| `closed` | 只有协作者能打开 |
| `tenant-readable` | 本租户拿到链接即可查看 |
| `tenant-editable` | 本租户拿到链接即可编辑 |
| `anyone-readable` | 互联网上任何人拿到链接即可查看 |

要调整时用 `+member-settings-set --link-share <值> --dry-run` 先看请求，说明影响（尤其 `anyone-readable` 会公开到外网）并取得确认后再 `--yes`；只给特定人看时用 `+member-add --perm view`。调整后再读一次 `+member-settings-get`。

## 6. 更新已有设计

1. 在已有仓库里 `git pull --rebase origin sprint/default`，确认云端没有别人（或妙搭云端 Agent）的新提交冲突。
2. 只改本次相关文件，再走第 5 节。
3. 非 fast-forward 时先 rebase 解决冲突，绝不 force-push。

## 7. 禁止事项

- 不用 `+html-publish` 发布新的创意模式产物，也不把它当 git 链路失败时的兜底；它只服务旧版无 Git 的存量 HTML 应用。
- 不推送到 `sprint/default` 以外的分支；`main` 由平台在发布成功后推进。
- 不把 commit、push 成功或 `+list is_published=true` 说成「已发布」。
- 不在页面、仓库、日志里留 token、cookie、`.env` 或带凭据的 URL。
