# Cursor 驱动飞书妙搭

在 Cursor 里接管、开发、排查和发布飞书妙搭（Miaoda / Spark）应用，并把 Cursor 产出的设计稿、HTML 页面、原型、deck 一条命令推送到妙搭，拿到可分享链接。

本项目思路借鉴 [reneexiaoxiao/codex-miaoda-driver](https://github.com/reneexiaoxiao/codex-miaoda-driver)（Codex 版 Skill），在 Cursor 语境下重写，并补充了：

- **Cursor 工具映射**：`lark-apps/creative-design` 只自带 Claude Code、Codex、Aily 的工具映射，本项目补齐 Cursor 版（`AskQuestion`、`GenerateImage`、`WebFetch`、`Task` 子代理、PowerShell 注意事项）。
- **一条命令推送**：`miaoda_push.py` 把 commit、推送 `sprint/default`、发起 release、用同一个 `release_id` 轮询到终态、回读访问范围固化下来，Git 凭证过期自动刷新重试一次，绝不 force-push。
- **按当前平台链路**（lark-cli 1.0.100）：`html` / `frontend` / `full_stack` 三类应用统一走 git + `+release-create` / `+release-get`，不再用旧的 `+html-publish`；协作者和链接分享用 `+member-*` / `+member-settings-*` 管理。

## 推送流程

```mermaid
flowchart LR
  design["Cursor 产出设计 / HTML"] --> init["apps +create / +init"]
  init --> push["git push sprint/default"]
  push --> rel["+release-create"]
  rel --> poll["+release-get 轮询"]
  poll --> scope["+access-scope-get"]
  scope --> url["online_url"]
```

## 依赖

- [lark-cli](https://www.npmjs.com/package/@larksuite/cli)（`npm install -g @larksuite/cli`），并完成 user 登录：`lark-cli auth login --domain apps`
- Git、Python 3.8+
- 推荐安装 `lark-apps`、`lark-shared` 技能（含 `creative-design` 设计资源）；没装时 Skill 会用 `lark-cli skills read lark-apps` 读取 CLI 内嵌的参考资料兜底

## 安装

Windows：

```powershell
git clone https://github.com/Yusibrave/cursor-miaoda-driver.git
cd cursor-miaoda-driver
powershell -ExecutionPolicy Bypass -File scripts/install.ps1
# 同时给某个项目装上 Cursor Rule：
powershell -ExecutionPolicy Bypass -File scripts/install.ps1 -Project <项目目录>
```

macOS / Linux：

```bash
git clone https://github.com/Yusibrave/cursor-miaoda-driver.git
cd cursor-miaoda-driver
bash scripts/install.sh            # 可加 --project <项目目录>
```

安装脚本会把 Skill 复制到 `~/.cursor/skills/cursor-miaoda-driver`，并检查 lark-cli、git、python、`lark-apps` / `lark-shared` 技能和飞书 user 登录状态。也可以从 [Releases](../../releases/latest) 下载 `cursor-miaoda-driver.zip`，解压到 `~/.cursor/skills/`。

## 在 Cursor 里使用

把设计推到妙搭：

```text
使用 cursor-miaoda-driver skill，帮我做一个产品发布会的落地页并推送到妙搭。
新建一个 html 应用，任务目录放在 ./launch-page。
做完直接发布，给我 online_url，并告诉我当前谁能访问。
```

接管已有应用：

```text
使用 cursor-miaoda-driver skill 接管这个妙搭应用：<妙搭链接或 app_id>。
先核对本地、远端 sprint/default 和线上版本，保留已有数据和未提交改动。
只完成我描述的改动，先 dry-run，确认后再发布。
```

单独执行推送脚本：

```bash
python ~/.cursor/skills/cursor-miaoda-driver/scripts/miaoda_push.py --repo ./launch-page -m "feat: 首版" --dry-run
python ~/.cursor/skills/cursor-miaoda-driver/scripts/miaoda_push.py --repo ./launch-page -m "feat: 首版"
```

输出 JSON 包含 `commit`、`release_id`、`status`、`online_url`、`access_scope`。创意模式（html）应用不支持 `+access-scope-get`，脚本会自动改查 `+member-settings-get`，在 `access_scope` 里给出 `link_share`（`closed` / `tenant-readable` / `tenant-editable` / `anyone-readable`）。退出码：0 已发布（或 dry-run 完成），1 发布失败，2 超时仍在发布，3 前置条件不满足（分支不对、非 fast-forward、敏感文件、缺 `app_id`）。

## 仓库结构

| 路径 | 说明 |
| --- | --- |
| `skills/cursor-miaoda-driver/SKILL.md` | 编排层：渐进加载、建立事实、选路径、验收、发布与完成口径 |
| `skills/cursor-miaoda-driver/references/` | 设计推送、Cursor 工具映射、创建与协作、Base、数据库、访问安全、发布可观测、失败模式 |
| `skills/cursor-miaoda-driver/scripts/miaoda_push.py` | 一条命令推送并发布 |
| `rules/miaoda-driver.mdc` | 可选的项目级 Cursor Rule |
| `scripts/install.ps1`、`scripts/install.sh` | 安装与依赖检查 |
| `scripts/check_skill_contract.py` | 结构、引用、必需概念、脱敏检查 |
| `scripts/build_release.py` | 打包 release 附件 |

## 开发检查

```bash
python scripts/check_skill_contract.py
python -m unittest discover -s tests -v
```

## 真机验证

v0.1.0 在 Windows 11 + PowerShell + lark-cli 1.0.84 上完成端到端验证：新建创意模式应用 → clone → 写入设计页 → `miaoda_push.py` 一条命令推送并发布，同一 `release_id` 在 20 秒内返回 `finished`，release 的 `commit_id` 与推送的 commit 一致，拿到 `/page/<token>` 形式的 `online_url`。验证中发现并已处理的平台行为记录在 `references/failure-patterns.md`：

- Windows 的 Git Credential Manager 会抢在 lark-cli helper 前面返回旧凭证；
- 刚创建的 release 偶尔短时间查不到；
- 创意模式应用不支持 `+access-scope-get`，可见范围由 `+member-settings` 的 `link_share` 决定。

v0.1.1 在 lark-cli 1.0.100 上复核：推送链路不变，`+member-settings-get` / `+member-settings-set --dry-run` 对创意模式应用可用。

## 完成口径

代码写好、推送成功、云端生成完成、发布成功、目标用户能用，各自需要证据。只有同一个 `release_id` 的 `+release-get` 返回 `finished`，才算「已发布」。

## License

[MIT](LICENSE)
