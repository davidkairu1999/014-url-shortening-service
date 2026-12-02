# Verification — Project 014

Observed with Python 3.12 and the pinned project-local environment. Evidence recorded at 2026-12-02T06:50:14.036431+00:00.

| Check | Actual result |
|---|---|
| Ruff lint / formatting | Passed |
| Automated pytest tests | 49 passed |
| Statement coverage | 381/428 = 89.02% |
| Branch coverage | 68/90 = 75.56% |
| Combined coverage | 86.68% |
| Dependency consistency | No broken requirements |
| Vulnerability audit | Zero known findings across 53 pinned dependencies |
| Source distribution / wheel | Built successfully |
| Clean installed wheel | Passed outside the source checkout; isolated import and both entry points |
| Installed loopback HTTP smoke | Passed with actual local servers |

Focused tests exercise eight barrier-synchronized HTTP redirects with exact aggregate count, collision recovery and five-attempt exhaustion, noncollision constraint failures without retries, counter overflow refusal, unsafe URLs, no destination networking, persistence and rollback of creation/redirect/deletion.


Actual clean installed-wheel HTTP demo verified link creation and lookup, zero initial count, two inspected 302 Location responses followed by an exact count of two, unsafe-scheme and URL-credential rejection (422), deletion (204), and missing lookup/redirect (404). The synthetic example.invalid destination was never fetched or followed.

The [actual installed HTTP transcript](demo.txt) and rendered image use synthetic data.
Tests and demonstrations use only in-process or owned loopback services. Dependency
installation and vulnerability auditing are separate network-enabled development steps.
The reproducible quality commands are in README and `.github/workflows/ci.yml`.

Coverage measures in-process execution. Installed subprocess paths are verified
separately and are not added to the percentages. Uncovered defensive/error paths
remain visible in the generated coverage report; no arbitrary target was imposed.
Starlette emits an observed deprecation warning for its HTTPX-based TestClient
compatibility; the pinned supported combination passes and the warning is not
suppressed. Dependency versions are pinned, not hash locked. Audit results describe
known advisories at execution time and do not guarantee future vulnerability absence.

Public release, matching CI and consolidated portfolio/index evidence are recorded
in [project-report.md](project-report.md). Personal documentation review, code
walkthrough and the reserved independent challenge remain pending.
