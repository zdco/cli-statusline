# CLI Statusline

**Claude Code** 与 **Antigravity CLI** 的自定义状态栏脚本及配置。

## 目录结构

```text
cli-statusline/
├── claude-code/
│   └── ccstatusline-settings.json   # ccstatusline 配置文件（~/.config/ccstatusline/settings.json）
└── antigravity/
    └── statusline.py                # Antigravity CLI 自定义状态栏脚本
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
