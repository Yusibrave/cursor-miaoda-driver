# Cursor 工具映射

`lark-apps/creative-design` 的正文使用与运行环境无关的工具名，并自带 `claude.md`、`codex.md`、`aily.md` 三份映射。在 Cursor 里运行时用本表替换，通用的文件读写、搜索、Shell 不再列出。`creative-design/` 不在 CLI 内嵌技能里，`lark-cli update` 装的全局 `lark-apps` 也可能没有它；找不到时按 [设计推送流程](design-push.md) 执行。

## 工具对照

| creative-design 工具名 | Cursor 中的做法 |
| --- | --- |
| `ask_user_question` | `AskQuestion`：一次 1-3 个承重问题，每题给 2 个以上选项，推荐项放第一位并标注；答案内联返回后再继续。Plan 模式下同样用它提问。 |
| `done`、`show_to_user` | 在最终回复里给出交付物绝对路径；图片用 Markdown 嵌入绝对路径。线上产物以 `online_url` 为准。 |
| `fork_verifier_agent` | `Task` 子代理（`generalPurpose` 或 `explore`），只读核对产物：React/Babel 路径、`createRoot` 挂载点、链接与锚点、控制台报错。 |
| `write_file`（含 `asset:`） | 常规文件写入/编辑工具；舍弃 asset review pane 概念。 |
| `copy_files` | Shell：Windows 用 `Copy-Item -Recurse`，macOS/Linux 用 `cp -r`。 |
| `read_file`、`list_files`、`view_image` | 常规读文件、Glob、Grep；读图片也用读文件工具。 |
| `eval_js`、`eval_js_user_view`、`run_script` | Shell 跑脚本；需要真实渲染时用 Cursor 浏览器工具（可用时）打开本地文件或 `online_url`，检查桌面与移动宽度和控制台。 |
| `web_fetch`、`web_search` | `WebFetch`、`WebSearch`。抓取失败要告诉用户，不凭 URL 猜内容。 |
| `generate_image` | `GenerateImage`。生成后先存到本地，再 `lark-cli apps +file-upload` 拿远端 URL 引用；不可用时用 SVG / CSS 图形兜底并注明。 |
| `search_images` | `WebSearch` 找来源 + Shell 下载到本地 + `+file-upload`。不要热链搜索结果原图，注意版权。 |
| `copy_starter_component` | Shell 复制 `<creative-design 目录>/starter-components/<file>` 到任务仓库；cwd 是应用仓库，不是 skill 目录。 |
| `invoke_skill("X")` | 读取 `<creative-design 目录>/references/<file>.md`。 |
| 文档解析（docx / pdf） | 读文件工具可直接读 PDF；docx 用 `pandoc` 或 `python -c` 配合 `python-docx` 转文本后读全文。 |
| 飞书文档 / Base 链接 | `lark-cli docs` / `lark-cli base`，或对应 `lark-doc`、`lark-base` 技能。 |

## Windows / PowerShell 注意

- PowerShell 5 里 `&&` 不可用：分成多条命令，或用 `; if ($?) { ... }`。
- `lark-cli apps` 的 `--file`、`--path`、`--output` 只接受 cwd 下的相对路径：先切到应用仓库再执行。
- `lark-cli` 是 node 包装脚本，stderr 会被 PowerShell 包成 `NativeCommandError`；以 JSON 的 `ok` 字段判断成败，不要只看退出码。
- Git 凭证由 `+git-credential-init` 写入本机 credential helper；不要把 token 拼进 remote URL。
- Git for Windows 默认在系统级配置了 `credential.helper=manager`，它先于 lark-cli 的 URL 级 helper 执行，可能返回旧凭证或弹出登录窗口。刷新凭证后仍认证失败时，只对该仓库 URL 重置 helper 列表（`<repo_url>` 用 `+git-credential-init` 返回的 `repository_url`）：

```powershell
$key = "credential.<repo_url>.helper"
$helper = git config --global --get $key      # lark-cli 写入的 helper
git config --global --unset-all $key
git config --global --add $key '""'           # 空值清空前面继承的 manager
git config --global --add $key $helper
```

## 子代理与并行

- 设计阶段可并行起 2-3 个 `Task` 子代理做不同方向的变体，但每个变体写在各自的任务目录（各自一个妙搭 html 应用），避免文件串台。
- 发布只由主代理执行：同一应用同一时刻只有一个写入者，一次只发一个 release。

## 交付

- 最终回复给出：任务仓库路径、commit、`release_id`、`online_url`、access scope。
- 没有 finished 的 release 就只报告本地路径和当前状态，不提供看似可访问的链接。
