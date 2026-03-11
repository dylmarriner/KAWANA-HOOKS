# ATLAS-GATE Templates Index

This directory mirrors the canonical ATLAS-GATE-MCP planning and execution template set used to produce lintable plans and executable workflows.

## Files

- `PLAN_SCAFFOLD.json` — canonical plan output shape for `lint_plan` / `save_plan`
- `ANTIGRAVITY_PLANNING_PROMPT.md` — canonical planning prompt that should generate a valid ATLAS-GATE JSON plan
- `WINDSURF_EXECUTION_PROMPT.md` — canonical execution prompt for exact plan execution
- `INTENT_ARTIFACT_TEMPLATE.md` — canonical intent artifact structure required before governed writes

## Use

1. Use `ANTIGRAVITY_PLANNING_PROMPT.md` to generate the plan.
2. Ensure the generated output matches `PLAN_SCAFFOLD.json` exactly.
3. Submit the plan to `lint_plan`, then `save_plan`.
4. Use `WINDSURF_EXECUTION_PROMPT.md` to execute the signed plan.
5. Create per-file artifacts using `INTENT_ARTIFACT_TEMPLATE.md`.