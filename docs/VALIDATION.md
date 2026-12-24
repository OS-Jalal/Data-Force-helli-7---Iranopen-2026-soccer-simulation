<div dir="ltr" align="left">

# Publication validation record

[English](VALIDATION.md) | [فارسی](VALIDATION.fa.md)

Prepared on 2026-10-19.

- Local Python: 3.12.14; local NumPy: 2.3.5. These describe smoke checks only, not a verified Webots runtime or competition environment.
- All 11 Python files parsed successfully.
- Local module imports passed.
- The entry point imported and initialized against a minimal test-only Webots Robot substitute; the substitute immediately returns -1 from step, so no simulation cycle runs.
- Valid list/dictionary compatibility packets parsed; a short malformed packet was rejected.
- Data initialization for Y1, Y2, and Y3 passed.
- Initial yellow role mapping was checked.
- Missing return from Roles.receiveRoles and inconsistent third role-packet field were reproduced and documented.
- Every distributed Python file matches its original archive entry byte for byte.
- All relative Markdown links resolve to included files.
- SHA-256 checksums are included at repository root.

Upstream setup reference: robocup-junior/rcj-soccersim, commit 446103610b63544dba784068b18a1c68b71433fc. This is not asserted to be the competition revision.

The source archive had no LICENSE, README, world file, lockfile, or Git history. The publication adds documentation, requirements, ignore rules, Apache-2.0 licensing, upstream attribution, and source checksums; it does not alter controller source.

No Webots executable was available on 2026-10-19, and no full match or physical simulation was run then. Competition placement and equal contributions are supplied by the mentor; the official league results table could not be independently retrieved during preparation. No final-match source identity is asserted.

## Update, 2026-12-24

- Webots R2025a on Windows 11, Python 3.13, NumPy 2.5.5.
- Four 600-second matches against the official sample team at simulator commit 4461036 ended 23–0, 30–0, 25–0 and 21–0.
- One more match with simulator commit a195015, whose world targets Webots R2027a, ended 25–0. It also ran in Webots R2025a, which warned about the newer world version.
- No controller printed a traceback or a runtime error in these five matches.
- The sample team lost 1–4 against itself in one match.
- `tests/test_controller.py` was added. The missing return value and the third role field are recorded there as expected failures.
- `.gitattributes` was added because Git on Windows could convert line endings, after which the published checksums no longer matched.
- The controller source is unchanged.

</div>
