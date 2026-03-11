# 404-w-library

Iron Ledger — grand census of 404wally's temple capabilities.

Tracks all skills, specialists (agents), MCP servers, and CLI tools in a single `manifest.json`.

## Contents

| File | Purpose |
|------|---------|
| `manifest.json` | Live capability census — auto-generated |
| `registry.py` | Scanner script — runs the census |

## Running the Census

```bash
cd ~/dev/Projects/404-w-library
python3 registry.py
git add manifest.json
git commit -m "census: $(date +%Y-%m-%d)"
git push origin main
```

## What Gets Scanned

| Source | Location |
|--------|----------|
| Skills | `~/.claude/skills/*/SKILL.md` |
| Agents | `~/.claude/agents/*.md` |
| MCPs | `~/.claude.json` → mcpServers |
| CLI Tools | Static manifest in `registry.py` |

## Integration

- **`temple-sync`** reads `manifest.json` to sync the operator portal
- **`iron-ledger`** skill invokes `registry.py` and commits here
