# INTENT ARTIFACTS MANDATORY — MCP REQUIREMENT

Every `write_file` operation MUST be preceded by a corresponding `.intent.md` file with exactly 8 sections.

## Mandatory Sections

1. **Purpose** (Plain English, min 30 chars, no code symbols)
   - Explain what this file does
   - No code: "function", "class", "const", backticks
   - No vague language: "may", "should", "optional", "try to"

2. **Authority** (Cryptographic authorization)
   ```
   Plan Signature: <base64_signature>
   Phase ID: <PHASE_NAME>
   ```

3. **Inputs** (What this depends on)
   - List files read, config used, external dependencies

4. **Outputs** (What is created/modified)
   - List files created/modified, state changes

5. **Invariants** (Rules that must hold)
   - Coverage > 80%
   - No TODO comments in code
   - All tests pass

6. **Failure Modes** (How this can fail)
   - File already exists
   - Dependencies missing
   - Insufficient permissions

7. **Debug Signals** (Observable markers)
   - Log lines: "File created at [path]"
   - Test markers: "Coverage report generated"

8. **Out-of-Scope** (Explicit boundaries)
   - Will NOT modify other files
   - Will NOT execute commands

## Validation Gates

Before `write_file` is called:
- [ ] File `<path>.intent.md` exists
- [ ] All 8 sections present
- [ ] Purpose min 30 chars, no code symbols
- [ ] Authority lists Plan Signature and Phase ID
- [ ] Inputs list all dependencies
- [ ] Outputs describe expected state change
- [ ] Invariants are observable/testable
- [ ] Failure Modes are specific
- [ ] Debug Signals are concrete
- [ ] Out-of-Scope is explicit

## Rejection Criteria

REJECT `write_file` if:
- Intent artifact missing
- Any section empty or malformed
- Authority doesn't match plan signature
- Authority phase_id doesn't match step
- Purpose contains code symbols or ambiguous language
- Invariants are not testable/observable
