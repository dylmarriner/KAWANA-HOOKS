# Harvested Agent Ecosystem

This directory catalogs agent-related assets discovered across the machine and imports representative configs, rules, and skill documents into `windsurf-hooker`.

## Sources discovered

- `/home/kubuntux/.agents` — large Claude/Copilot-style skill library
- `/home/kubuntux/.codeium/windsurf` — Windsurf runtime config, hooks, and skills
- `/home/kubuntux/.gemini/antigravity` — Antigravity MCP config and skills
- `/home/kubuntux/openclaw` — OpenClaw repo with AGENTS rules and 50+ skills
- `/home/kubuntux/.windsurf` — Windsurf app/runtime folder discovered during scan
- `/home/kubuntux/.antigravity_memory` — Antigravity memory instructions

## Imported into this repo

### Configs
- `configs/codeium-windsurf-mcp_config.json`
- `configs/codeium-windsurf-hooks.json`
- `configs/gemini-antigravity-mcp_config.json`

### Docs / rules / representative skills
- `docs/openclaw-AGENTS.md`
- `docs/antigravity-memory-AGENTS.md`
- `docs/skill-router-SKILL.md`
- `docs/react-best-practices-SKILL.md`
- `docs/react-best-practices-AGENTS.md`

### Indexes
- `indexes/agents-home-skills-sample.txt`
- `indexes/openclaw-skills.txt`
- `indexes/gemini-antigravity-skills.txt`
- `indexes/codeium-windsurf-skills.txt`

### Inventory
- `inventory.json`

## Key counts observed

- `.agents/skills`: 612 skill directories discovered
- `openclaw/skills`: 52 skill directories discovered
- `.gemini/antigravity/skills`: 18 skill directories discovered
- `.codeium/windsurf/skills`: 11 skill directories discovered

## Notes

This harvest intentionally catalogs and copies representative assets instead of mirroring every discovered directory, because several sources are very large and include vendor/runtime content that would overwhelm this repository.
