## Summary

<!-- Describe what this PR changes and why. Link any related issue(s). -->

## Target Branch & Scope

- [ ] Targets **`dev`** (never `main`; CI promotes `dev` -> `main` automatically)
- [ ] Follows Latter's zero-legacy invariant (one canonical path; no backward-compatibility shims or dead aliases)
- [ ] Preserves Home Assistant Recorder hygiene (no polling loops, no 1 Hz timers, no high-churn attributes recorded to SQLite, no foreign entity registry mutations)
- [ ] Uses Home Assistant / Latter terminology (`System`, `Sites`, `Areas`, `Devices`, `Roles`, `Policies`, `Bridges`) and keeps `strings.json` / `translations/en.json` byte-identical

## Verification

- [ ] `python tools/gen_studio_schema.py --check`
- [ ] `python tools/verify_ha.py`
- [ ] `ruff check custom_components/latter tests tools`
- [ ] `mypy custom_components/latter`
- [ ] `pytest tests --cov=custom_components.latter --cov-fail-under=95 -q`
- [ ] If Studio UI changed: `node --no-warnings frontend_src/build.mjs --check --typecheck` and `npm --prefix frontend_src test`

## Developer Certificate of Origin (DCO)

- [ ] Every commit includes a `Signed-off-by: Name <email>` trailer (`git commit -s`) certifying compliance with the [Developer Certificate of Origin](https://developercertificate.org/)
