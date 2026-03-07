---
description: Standardized workflow for Antigravity planning.
---

# create-plan

Follow this workflow whenever you are asked to generate a plan:

1.  **Analysis Phase**:
    - Research the requested changes and existing codebase.
    - Identify all impacted components and dependencies.
2.  **Drafting Phase**:
    - Use the 7-section ATLAS-GATE v2 scaffold.
    - Implement binary language for all constraints.
3.  **Scrubbing Phase**:
    - Ensure no "bullshit markers" (TODO, stubs) exist in the proposed code blocks.
    - Verify all 7 sections are populated with actionable content.
4.  **Verification Phase**:
    - Use `mcp_atlas-gate-antigravity_lint_plan` to validate the draft.
5.  **Finalization Phase**:
    - Use `mcp_atlas-gate-antigravity_save_plan` to commit and sign the plan.
    - Provide the user with the plan's location and signature reference.
