#!/usr/bin/env python3
"""
Iron Ledger — registry.py
Grand census of temple capabilities for 404wally.
Scans skills, agents, MCPs, and CLI tools into manifest.json.

Features:
  - Frontmatter-aware parsing (name, description, section, triggers, chains)
  - File mtime timestamps per entry
  - Diff report vs previous manifest (added / removed / changed)
  - Health checks (missing description, empty name, broken frontmatter)
  - Categories/tags from section + type frontmatter fields
"""

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

CLAUDE_DIR = Path.home() / ".claude"
SKILLS_DIR = CLAUDE_DIR / "skills"
AGENTS_DIR = CLAUDE_DIR / "agents"
CLAUDE_JSON = Path.home() / ".claude.json"
OUTPUT = Path(__file__).parent / "manifest.json"


# ── Frontmatter parser ────────────────────────────────────────────────────────

def parse_frontmatter(content: str) -> tuple[dict, str]:
    """Extract YAML-ish frontmatter from content. Returns (meta_dict, body)."""
    meta = {}
    body = content
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
    if not match:
        return meta, body
    body = content[match.end():]
    fm_text = match.group(1)
    # Parse simple key: value lines (handles quoted and unquoted values)
    for line in fm_text.splitlines():
        kv = re.match(r"^(\w[\w-]*):\s*(.*)$", line)
        if kv:
            key, val = kv.group(1), kv.group(2).strip().strip('"').strip("'")
            if val:
                meta[key] = val
        # list items under a key
        list_item = re.match(r"^\s+-\s+(.+)$", line)
        if list_item and "last_key" in locals():
            if not isinstance(meta.get(last_key), list):
                meta[last_key] = []
            meta[last_key].append(list_item.group(1).strip().strip('"'))
        if kv:
            last_key = kv.group(1)
    return meta, body


def file_mtime_iso(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()


# ── Scanners ──────────────────────────────────────────────────────────────────

def scan_skills() -> tuple[list, list]:
    """Returns (skills, health_issues)."""
    skills = []
    issues = []

    if not SKILLS_DIR.exists():
        return skills, issues

    for skill_dir in sorted(SKILLS_DIR.iterdir()):
        if not skill_dir.is_dir():
            continue
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            issues.append({"id": skill_dir.name, "type": "skills", "issue": "SKILL.md missing"})
            continue

        content = skill_md.read_text(errors="replace")
        meta, body = parse_frontmatter(content)

        # Name: prefer # heading (human-readable), fallback to frontmatter name, fallback to dir name
        heading = re.search(r"^#\s+(.+)", body, re.MULTILINE)
        if heading:
            name = heading.group(1).strip()
        elif meta.get("name"):
            name = meta["name"]
        else:
            name = skill_dir.name

        # Description: prefer frontmatter, fallback to blockquote in body
        description = meta.get("description", "")
        if not description:
            bq = re.search(r"^>\s*[*_]?(.+?)[*_]?\s*$", body, re.MULTILINE)
            description = bq.group(1).strip() if bq else ""

        # Health checks — only flag truly missing data
        if not description:
            issues.append({"id": skill_dir.name, "type": "skills", "issue": "missing description"})
        if not heading and not meta.get("name"):
            issues.append({"id": skill_dir.name, "type": "skills", "issue": "no heading or name found"})

        skills.append({
            "id": skill_dir.name,
            "name": name,
            "description": description[:300],
            "section": meta.get("section", meta.get("type", "general")),
            "status": meta.get("status", "active"),
            "triggers": meta.get("triggers", []) if isinstance(meta.get("triggers"), list) else [],
            "chains": meta.get("chains", []) if isinstance(meta.get("chains"), list) else [],
            "path": str(skill_md.relative_to(Path.home())),
            "updated_at": file_mtime_iso(skill_md),
        })

    return skills, issues


def scan_agents() -> tuple[list, list]:
    """Returns (agents, health_issues)."""
    agents = []
    issues = []

    if not AGENTS_DIR.exists():
        return agents, issues

    for agent_file in sorted(AGENTS_DIR.glob("*.md")):
        content = agent_file.read_text(errors="replace")
        meta, body = parse_frontmatter(content)

        heading = re.search(r"^#\s+(.+)", body, re.MULTILINE)
        if heading:
            name = heading.group(1).strip()
        elif meta.get("name"):
            name = meta["name"]
        else:
            name = agent_file.stem

        description = meta.get("description", "")
        if not description:
            lines = [l.strip() for l in body.splitlines() if l.strip() and not l.startswith("#")]
            description = lines[0][:300] if lines else ""

        if not description:
            issues.append({"id": agent_file.stem, "type": "agents", "issue": "missing description"})

        agents.append({
            "id": agent_file.stem,
            "name": name,
            "description": description[:300],
            "section": meta.get("section", meta.get("type", "agent")),
            "path": str(agent_file.relative_to(Path.home())),
            "updated_at": file_mtime_iso(agent_file),
        })

    return agents, issues


def scan_mcps() -> list:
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
                "updated_at": file_mtime_iso(CLAUDE_JSON),
            })
    except Exception:
        pass
    return mcps


CLI_TOOLS = [
    {"id": "gh",       "name": "GitHub CLI",    "description": "GitHub operations — repos, PRs, issues, releases",     "section": "vcs"},
    {"id": "git",      "name": "Git",            "description": "Version control",                                      "section": "vcs"},
    {"id": "python3",  "name": "Python 3",       "description": "Scripting and automation",                             "section": "runtime"},
    {"id": "node",     "name": "Node.js",        "description": "JavaScript runtime",                                   "section": "runtime"},
    {"id": "bun",      "name": "Bun",            "description": "Fast JS runtime and package manager",                  "section": "runtime"},
    {"id": "vercel",   "name": "Vercel CLI",     "description": "Deploy and manage Vercel projects",                    "section": "deploy"},
    {"id": "supabase", "name": "Supabase CLI",   "description": "Local Supabase dev and migrations",                   "section": "deploy"},
    {"id": "ffmpeg",   "name": "FFmpeg",         "description": "Audio/video processing",                              "section": "media"},
    {"id": "yt-dlp",  "name": "yt-dlp",         "description": "Video downloader",                                     "section": "media"},
    {"id": "jq",       "name": "jq",             "description": "JSON processor",                                       "section": "util"},
    {"id": "claude",   "name": "Claude Code",    "description": "Anthropic Claude Code CLI",                           "section": "ai"},
]


# ── Diff engine ───────────────────────────────────────────────────────────────

def compute_diff(prev: dict, curr: dict) -> dict:
    """Compare previous and current manifests. Returns diff report."""
    diff = {"added": [], "removed": [], "changed": []}

    for category in ("skills", "agents", "mcps"):
        prev_items = {x["id"]: x for x in prev.get(category, [])}
        curr_items = {x["id"]: x for x in curr.get(category, [])}

        for id_ in sorted(curr_items.keys() - prev_items.keys()):
            diff["added"].append({"type": category, "id": id_, "name": curr_items[id_].get("name", id_)})

        for id_ in sorted(prev_items.keys() - curr_items.keys()):
            diff["removed"].append({"type": category, "id": id_, "name": prev_items[id_].get("name", id_)})

        for id_ in sorted(curr_items.keys() & prev_items.keys()):
            p, c = prev_items[id_], curr_items[id_]
            changes = []
            for field in ("name", "description", "section", "status"):
                if p.get(field) != c.get(field):
                    changes.append(field)
            if changes:
                diff["changed"].append({"type": category, "id": id_, "fields": changes})

    return diff


# ── Category summary ──────────────────────────────────────────────────────────

def build_category_index(skills: list) -> dict:
    """Group skill IDs by section."""
    index: dict = {}
    for skill in skills:
        section = skill.get("section") or "general"
        index.setdefault(section, []).append(skill["id"])
    return {k: sorted(v) for k, v in sorted(index.items())}


# ── Main ──────────────────────────────────────────────────────────────────────

def run_census():
    print("Iron Ledger — running census...")

    # Load previous manifest for diffing
    prev_manifest = {}
    if OUTPUT.exists():
        try:
            prev_manifest = json.loads(OUTPUT.read_text())
        except Exception:
            pass

    skills, skill_issues = scan_skills()
    agents, agent_issues = scan_agents()
    mcps = scan_mcps()
    all_issues = skill_issues + agent_issues

    # Annotate CLI tools with timestamp (static, use now if no prev)
    now_iso = datetime.now(timezone.utc).isoformat()
    cli_tools = []
    prev_cli = {x["id"]: x for x in prev_manifest.get("cli_tools", [])}
    for tool in CLI_TOOLS:
        entry = dict(tool)
        entry["updated_at"] = prev_cli.get(tool["id"], {}).get("updated_at", now_iso)
        cli_tools.append(entry)

    manifest = {
        "meta": {
            "generated_at": now_iso,
            "owner": "404wally",
            "repo": "404-w-library",
            "census_version": 2,
        },
        "summary": {
            "skills": len(skills),
            "agents": len(agents),
            "mcps": len(mcps),
            "cli_tools": len(cli_tools),
            "total": len(skills) + len(agents) + len(mcps) + len(cli_tools),
            "health_issues": len(all_issues),
        },
        "categories": build_category_index(skills),
        "skills": skills,
        "agents": agents,
        "mcps": mcps,
        "cli_tools": cli_tools,
        "health": all_issues,
    }

    # Compute diff before writing
    diff = compute_diff(prev_manifest, manifest)
    manifest["diff"] = diff

    OUTPUT.write_text(json.dumps(manifest, indent=2))

    # ── Report ──────────────────────────────────────────────────────────────
    print(f"\n  Skills    : {len(skills)}")
    print(f"  Agents    : {len(agents)}")
    print(f"  MCPs      : {len(mcps)}")
    print(f"  CLI Tools : {len(cli_tools)}")
    print(f"  Total     : {manifest['summary']['total']}")

    # Categories
    print(f"\n  Categories ({len(manifest['categories'])}):")
    for section, ids in manifest["categories"].items():
        print(f"    {section:<20} {len(ids):>3} skills")

    # Diff
    total_changes = len(diff["added"]) + len(diff["removed"]) + len(diff["changed"])
    if prev_manifest and total_changes:
        print(f"\n  Changes since last census:")
        for item in diff["added"]:
            print(f"    + [{item['type']}] {item['id']}")
        for item in diff["removed"]:
            print(f"    - [{item['type']}] {item['id']}")
        for item in diff["changed"]:
            print(f"    ~ [{item['type']}] {item['id']} ({', '.join(item['fields'])} changed)")
    elif prev_manifest:
        print(f"\n  No changes since last census.")
    else:
        print(f"\n  First census — no diff available.")

    # Health
    if all_issues:
        print(f"\n  Health issues ({len(all_issues)}):")
        for issue in all_issues[:20]:
            print(f"    ! [{issue['type']}] {issue['id']}: {issue['issue']}")
        if len(all_issues) > 20:
            print(f"    ... and {len(all_issues) - 20} more (see manifest health field)")
    else:
        print(f"\n  Health: all clear.")

    print(f"\nManifest written to {OUTPUT}")
    return manifest


if __name__ == "__main__":
    run_census()
