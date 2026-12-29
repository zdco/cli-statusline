# CLI Statusline

Custom statusline scripts and configurations for **Claude Code** and **Antigravity CLI**.

## Structure

```text
cli-statusline/
├── claude-code/
│   └── ccstatusline-settings.json   # ccstatusline config (~/.config/ccstatusline/settings.json)
└── antigravity/
    └── statusline.py                # Custom statusline script for Antigravity CLI
```

## Claude Code (`ccstatusline`)

Copy the config to `~/.config/ccstatusline/settings.json`:

```bash
mkdir -p ~/.config/ccstatusline
cp claude-code/ccstatusline-settings.json ~/.config/ccstatusline/settings.json
```

Configure `~/.claude/settings.json`:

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

## Antigravity CLI (`agy`)

Styled after `ccstatusline`, displaying:
- Active model (`brightCyan`)
- Current working directory (`brightBlue`) + Git branch (`brightMagenta`)
- 16-block context window progress bar with token count and percentage (`bold brightWhite`)
- Session elapsed time from `transcript.jsonl` (`white`)
- Total and Output token counts (`white`)

Example output:

```text
Gemini 4 Neon (High) | /home/user/project (main) | [█░░░░░░░░░░░░░░░] 84k/1.0M (8%) | 19m | Total: 149k Out: 61k
```

Copy the script to `~/.gemini/antigravity-cli/`:

```bash
cp antigravity/statusline.py ~/.gemini/antigravity-cli/statusline.py
chmod +x ~/.gemini/antigravity-cli/statusline.py
```

Configure `~/.gemini/antigravity-cli/settings.json`:

```json
{
  "statusLine": {
    "type": "command",
    "command": "~/.gemini/antigravity-cli/statusline.py",
    "enabled": true
  }
}
```
