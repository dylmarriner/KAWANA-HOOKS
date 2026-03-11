# Intent Artifact Template

Create one `.intent.md` file for each governed file write.

Save as `FILENAME.intent.md` beside the target file.

## Canonical Structure

```markdown
# Intent Artifact: [FILENAME]

## Purpose
[Plain English explanation of why this file is being created or modified]

## Authorization
- Plan ID: [plan_metadata.plan_id]
- Phase: [phase_definitions.phase_id]
- Role: EXECUTABLE
- Signature: [atlas_gate_plan_signature]

## Content Description
[Plain English description of what the file contains]

## Change Justification
[Why this change is necessary for the plan objective]

## Constraints
[Applicable MUST / MUST NOT constraints from the plan]

## Error Handling
[How errors and edge cases are handled]

## Verification
[How this file will be verified after writing]

## Audit Trail
[How this write is tracked in the audit system]
```

## Requirements

- The artifact MUST exist before the governed `write_file` call.
- The plan ID, phase ID, and signature MUST exactly match the approved plan.
- The content description MUST be plain English, not code.
- Verification MUST map to the plan phase's `verification_commands`.