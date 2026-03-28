---
name: skill-router
description: Intelligently routes user requests to the most appropriate Claude Code skill. ALWAYS use this skill FIRST when user asks for help, mentions "skill", "which", "how to", or seems unsure about which approach to take. This is the default entry point for all skill-related requests.
allowed-tools: Read, AskUserQuestion, WebSearch, Grep
---

# Skill Router

An intelligent router that analyzes user requests and recommends the most appropriate Claude Code skill for the task.

## Core behavior

- Detect when the user is unsure which skill to use.
- Analyze task type, context, and complexity.
- Match the request to the best skill or a short list of likely skills.
- Ask clarification questions when intent is ambiguous.
- Present a recommendation with rationale.

## Example recommendations

- Pull request review → `code-reviewer`
- Bug investigation → `debugger`
- Refactor request → `refactoring-specialist`
- API design → `api-designer`
- Testing help → `test-automator`
- Multi-session resumable work → `long-task-coordinator`

## Output pattern

Recommended Skill: `{skill-name}`

- Why it fits
- What it does
- Best use cases
- Offer alternatives if confidence is not high
