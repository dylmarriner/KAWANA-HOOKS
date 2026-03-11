# MCP TOOLS ONLY — NO DIRECT FILESYSTEM

All file operations MUST go through MCP tools. Direct filesystem access is BLOCKED.

## Allowed Operations

Use these MCP tools:
- `begin_session` - Initialize session
- `read_file` - Read file via MCP
- `write_file` - Write file via MCP
- `list_plans` - List approved plans
- `read_audit_log` - Read audit trail
- `verify_workspace_integrity` - Verify no unexpected mutations
- `replay_execution` - Replay past execution
- `generate_attestation_bundle` - Create immutable proof
- `verify_attestation_bundle` - Verify cryptographic bundle
- `export_attestation_bundle` - Export for compliance

## BLOCKED Operations

These are REJECTED with no fallback:
- Direct filesystem read: `fs.readFileSync()`, `open()`, etc.
- Direct filesystem write: `fs.writeFileSync()`, `open()`, etc.
- Command execution: `child_process.exec()`, `subprocess.Popen()`, `os.system()`, etc.
- Network access: `socket.connect()`, `urllib.urlopen()`, etc.
- Environment modification: Setting env vars, modifying sys.path, etc.

## Why

1. **Auditability**: All operations logged in immutable JSONL
2. **Authorization**: MCP tools enforce plan signature authorization
3. **Confinement**: Workspace boundaries enforced
4. **Determinism**: Reproducible execution via audit trail

## Enforcement

`pre_mcp_tool_use` hook checks:
- Tool name must be in allowlist
- Plan signature must authorize this tool
- Session must be in ACTIVE state

If any check fails: REJECT and HALT
