#!/usr/bin/env python3
"""
Iron Ledger — registry.py
Grand census of temple capabilities for 404wally.
Scans skills, agents, MCPs, and CLI tools into manifest.json.
"""

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

CLAUDE_DIR = Path.home() / ".claude"
SKILLS_DIR = CLAUDE_DIR / "skills"
AGENTS_DIR = CLAUDE_DIR / "agents"
CLAUDE_JSON = Path.home() / ".claude.json"
OUTPUT = Path(__file__).parent / "manifest.json"


def scan_skills():
    skills = []
    if not SKILLS_DIR.exists():
        return skills
    for skill_dir in sorted(SKILLS_DIR.iterdir()):
        if not skill_dir.is_dir():
            continue
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            continue
        content = skill_md.read_text(errors="replace")
        # Extract first heading as name
        name_match = re.search(r"^#\s+(.+)", content, re.MULTILINE)
        name = name_match.group(1).strip() if name_match else skill_dir.name
        # Extract description (first non-empty line after heading or blockquote)
        desc_match = re.search(r"^>\s*[*_]?(.+?)[*_]?\s*$", content, re.MULTILINE)
        if not desc_match:
            # fallback: second non-empty line
            lines = [l.strip() for l in content.splitlines() if l.strip() and not l.startswith("#")]
            desc = lines[0] if lines else ""
        else:
            desc = desc_match.group(1).strip()
        skills.append({
            "id": skill_dir.name,
            "name": name,
            "description": desc[:200],
            "path": str(skill_md.relative_to(Path.home())),
        })
    return skills


def scan_agents():
    agents = []
    if not AGENTS_DIR.exists():
        return agents
    for agent_file in sorted(AGENTS_DIR.glob("*.md")):
        content = agent_file.read_text(errors="replace")
        name_match = re.search(r"^#\s+(.+)", content, re.MULTILINE)
        name = name_match.group(1).strip() if name_match else agent_file.stem
        desc_lines = [l.strip() for l in content.splitlines() if l.strip() and not l.startswith("#")]
        desc = desc_lines[0][:200] if desc_lines else ""
        agents.append({
            "id": agent_file.stem,
            "name": name,
            "description": desc,
            "path": str(agent_file.relative_to(Path.home())),
        })
    return agents


def scan_mcps():
    mcps = []
    if not CLAUDE_JSON.exists():
        return mcps
    try:
        data = json.loads(CLAUDE_JSON.read_text())
        servers = data.get("mcpServers", {})
        for name, config in servers.items():
            mcps.append({
                "id": name,
                "name": name,
                "command": config.get("command", ""),
                "type": config.get("type", "stdio"),
            })
    except Exception:
        pass
    return mcps


CLI_TOOLS = [
    {"id": "gh", "name": "GitHub CLI", "description": "GitHub operations — repos, PRs, issues, releases"},
    {"id": "git", "name": "Git", "description": "Version control"},
    {"id": "python3", "name": "Python 3", "description": "Scripting and automation"},
    {"id": "node", "name": "Node.js", "description": "JavaScript runtime"},
    {"id": "bun", "name": "Bun", "description": "Fast JS runtime and package manager"},
    {"id": "vercel", "name": "Vercel CLI", "description": "Deploy and manage Vercel projects"},
    {"id": "supabase", "name": "Supabase CLI", "description": "Local Supabase dev and migrations"},
    {"id": "ffmpeg", "name": "FFmpeg", "description": "Audio/video processing"},
    {"id": "yt-dlp", "name": "yt-dlp", "description": "Video downloader"},
    {"id": "jq", "name": "jq", "description": "JSON processor"},
    {"id": "claude", "name": "Claude Code", "description": "Anthropic Claude Code CLI"},
]


def run_census():
    print("Iron Ledger — running census...")
    skills = scan_skills()
    agents = scan_agents()
    mcps = scan_mcps()

    manifest = {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "owner": "404wally",
            "repo": "404-w-library",
        },
        "summary": {
            "skills": len(skills),
            "agents": len(agents),
            "mcps": len(mcps),
            "cli_tools": len(CLI_TOOLS),
            "total": len(skills) + len(agents) + len(mcps) + len(CLI_TOOLS),
        },
        "skills": skills,
        "agents": agents,
        "mcps": mcps,
        "cli_tools": CLI_TOOLS,
    }

    OUTPUT.write_text(json.dumps(manifest, indent=2))

    print(f"  Skills    : {len(skills)}")
    print(f"  Agents    : {len(agents)}")
    print(f"  MCPs      : {len(mcps)}")
    print(f"  CLI Tools : {len(CLI_TOOLS)}")
    print(f"  Total     : {manifest['summary']['total']}")
    print(f"\nManifest written to {OUTPUT}")
    return manifest


if __name__ == "__main__":
    run_census()
