# MUMU-TOOL

Build game automation with Python workflows, supported state readers and ADB.
Game-specific code, assets and settings belong in games/<game_id>/.
Shared code belongs in src/core and src/controller. Keep UI game-independent.

Before starting a game task, read its README and record the goal, initial state,
spending limits and stopping conditions. Update supported workflows and actual
verification results before completing the task. Create new plugins with
scripts/new_tool.py. Use .agents/skills/mumu-build-tool and mumu-run-tool.

Use docs/LESSONS.md for practical recognition and action verification guidance.
Keep account data, logs, screenshots and machine config out of Git.
Avoid requirements for model files, root or training unless a tool actually needs them.
Tests should cover recognition ambiguity, dry-run and meaningful state transitions.
