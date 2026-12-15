---
name: mumu-build-tool
description: Start or extend an Android game automation tool in MUMU-TOOL, including its per-game documentation and verification status.
---

Read the game's manifest and README before changing behavior. For a new game run `python scripts/new_tool.py game_id "Game name" com.vendor.game "First task"`. For an existing game add a task entry to its README when work begins. Record the starting screen, outcome, spending limits and stopping condition supplied by the user.

Keep decisions, recognition assets and settings in the game plugin. Reuse core device discovery and vision. Add a shared API only when it serves more than this workflow. Update docs/MULTI_GAME_GUIDE.md when the shared contract changes. Record the test result and actual supported screens in the game's README.
