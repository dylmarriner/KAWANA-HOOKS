# AGENTS.md

## Operating Rules
- Check `/home/fedux/.antigravity_memory/SESSION-STATE.md` every session.
- Write critical context to `SESSION-STATE.md` before responding using the WAL protocol.
- Check Obsidian vault at `/home/fedux/founder-vault` when querying knowledge.
- Avoid making project-specific assumptions if global context is available.

## Memory Recall
Before answering questions about prior work, decisions, dates, people, preferences, or todos:
1. Run memory_search with relevant query (refer to `.antigravity_memory`)
2. Use memory_get to pull specific lines if needed
3. If low confidence after search, say you checked
