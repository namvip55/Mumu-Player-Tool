---
name: mumu-run-tool
description: Run and verify a MUMU-TOOL plugin on a specific MuMuPlayer instance, including dry runs and diagnosing blocked actions.
---

Read the selected game's README. List instances with `python -m src.main --mode list-instances`. If needed connect the MuMu ADB executable to the configured local instance port. Use the same explicit `--game` and `--adb-serial` for probe, live --dry-run, and the authorized live run. Verify the foreground package against the manifest before sending input. Check that the dry run reports the expected screen and action. Record the observed transition or blocker in the game's README. A successful probe alone verifies connectivity, not gameplay.
