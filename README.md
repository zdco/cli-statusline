# CLI Statusline

**Claude Code**、**Antigravity CLI** 与 **Codex CLI** 的状态栏脚本及配置。

## 目录结构

```text
cli-statusline/
├── claude-code/
│   └── ccstatusline-settings.json   # ccstatusline 配置文件（~/.config/ccstatusline/settings.json）
├── antigravity/
│   └── statusline.py                # Antigravity CLI 自定义状态栏脚本
└── codex/
    ├── config.toml                  # Codex CLI 自定义状态栏配置片段
    ├── statusline.py                # Codex MCP 状态栏脚本
    └── test_statusline.py           # 脚本和协议测试
```

## Claude Code（基于 `ccstatusline`）

1. 将配置文件复制到 `~/.config/ccstatusline/settings.json`：

```bash
mkdir -p ~/.config/ccstatusline
cp claude-code/ccstatusline-settings.json ~/.config/ccstatusline/settings.json
```

2. 在 `~/.claude/settings.json` 中启用状态栏：

```json
{
  "statusLine": {
    "type": "command",
    "command": "ccstatusline",
    "padding": 0,
    "refreshInterval": 30
  }
}
```

## Antigravity CLI（`agy`）

按 `ccstatusline` 风格 1:1 复刻，支持显示：
- 当前模型（亮青色）
- 当前工作目录（亮蓝色）+ Git 分支（亮紫色，非 Git 仓库自动隐藏）
- 16 格上下文窗口进度条、Token 用量与百分比（加粗亮白色）
- 会话时长（从 `transcript.jsonl` 首条记录计算，不足 1 分钟自动隐藏）
- 累计总 Token 与输出 Token（为 0 时自动隐藏）

效果示例：

```text
Gemini 4 Neon (High) | /home/user/project (main) | [█░░░░░░░░░░░░░░░] 84k/1.0M (8%) | 19m | Total: 149k Out: 61k
```

1. 将脚本复制到 `~/.gemini/antigravity-cli/` 并赋予执行权限：

```bash
cp antigravity/statusline.py ~/.gemini/antigravity-cli/statusline.py
chmod +x ~/.gemini/antigravity-cli/statusline.py
```

2. 在 `~/.gemini/antigravity-cli/settings.json` 中配置状态栏：

```json
{
  "statusLine": {
    "type": "command",
    "command": "~/.gemini/antigravity-cli/statusline.py",
    "enabled": true
  }
}
```

## Codex CLI（MCP 自定义状态栏）

适配 Codex CLI 0.180.0，通过官方 MCP 状态栏扩展接口，按 Claude Code / agy
风格显示亮青色模型、亮蓝色目录、亮紫色 Git 分支、加粗白色 16 格上下文条、
会话时长、累计 Token 与输出 Token，字段之间使用灰色 ` | ` 分隔。

```text
GPT-6.3 Astra (high) | /home/user/project (main) | [█░░░░░░░░░░░░░░░] 84k/1.0M (8%) | 19m | Total: 149k Out: 61k
```

1. 安装脚本并注册 MCP 服务，使用你实际运行的 Codex 0.180.0 可执行文件。

```bash
mkdir -p ~/.codex
cp codex/statusline.py ~/.codex/statusline.py
codex mcp add cli-statusline -- python3 -u "$HOME/.codex/statusline.py"
```

2. 在 `~/.codex/config.toml` 已有的 `[tui]` 下添加或更新以下字段，保留其他设置。

```toml
[tui]
status_line_provider = { server = "cli-statusline", tool = "statusline" }
```

[`codex/config.toml`](codex/config.toml) 提供完整配置片段，手动配置 MCP 时请将脚本路径
替换为实际绝对路径。不要直接覆盖整个用户配置，也不要重复声明已有的 TOML 表。
如果设置了 `features.tui_extensions_statusline = false`，需将其改为 `true`。
脚本只使用 Python 3 标准库，无额外依赖。

3. 退出后重新启动 Codex，让连接的 app server 加载新增 MCP 服务。如仍显示内置栏，
通过 `/statusline` → **Choose a status line provider** 选择
**CLI Statusline (Claude / agy style)**。切回 **Default status line** 可恢复内置状态栏。
修改脚本后需要重启对应 MCP 进程。

### 显示与数据来源

- 模型、推理等级、目录、上下文和 Token 使用 Codex 当前显示会话的实时快照。
- Git 分支在后台查询，缓存 5 秒。首次查询完成前隐藏分支，后续刷新期间或查询超时时
  保留上次结果。非 Git 仓库自动隐藏分支。
- 会话时长从 `$CODEX_HOME/sessions`（默认 `~/.codex/sessions`）中匹配会话的
  rollout 首条记录计算，不足一分钟隐藏。若本地记录不可用则隐藏，不使用其他会话的数据。
- 累计 Token 为总输入与输出之和，总输入已包含缓存 Token，避免重复累加。
- API 未提供上下文数据时隐藏进度条。只提供百分比时不推算 Token 数量。
- 使用固定 RGB 近似参考脚本的亮色，实际颜色取决于终端支持。窄窗口由 Codex
  自动处理换行，无法保证与其他 CLI 的边距和折行位置完全相同。
- 状态栏每秒刷新，服务在本机运行，不发起网络请求。快照由 Codex 通过 MCP 传入。

### 测试

```bash
python3 -m unittest discover -s codex -p 'test_*.py' -v
```

官方接口参考使用 Codex `rust-v0.180.0` 的
[create-statusline 指南](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/skills/src/assets/samples/create-statusline/SKILL.md)。
