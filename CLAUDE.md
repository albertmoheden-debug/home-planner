# Home Planner

- **Helping someone with their house:** read [START.md](START.md) (first time) and
  [prompts/AI_RULES.md](prompts/AI_RULES.md).
- **Working on the code:**
  - Commands live in `addon/home_planner/`. The public list is `api.COMMANDS`; every
    command takes cm and degrees and returns a dict made with `util.report`.
  - Names follow [docs/naming.md](docs/naming.md). Change the spec and `naming.py`
    together.
  - Run the tests headless before committing: `.\tests\run_tests.ps1`.
  - Never commit floor plans, photos, .blend files or makers' 3D models. Local experiments
    go in `private/`, which git ignores.
  - Small releases: update `CHANGELOG.md`, bump `blender_manifest.toml`, and tag
    `vX.Y.Z`.
