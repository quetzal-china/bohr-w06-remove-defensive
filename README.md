# Bohr W06: Removing Redundant Defensive Hedging in Scientific Manuscripts (`challenge-44dab433`)

Pure Python stdlib closed-loop skill for scanning 5 categories of redundant defensive hedging, preserving numbers/citations/necessary study boundaries without overclaiming, and delivering v0.6 contract-validated JSON outputs.

## Layout
- [`skill/`](skill/) — Submission-ready pure UTF-8 text Skill package (`SKILL.md`, `SUBMISSION.md`, `GITHUB_URL.txt`, `references/DEHEDGE_PLAYBOOK.md`, `scripts/*.py`)
- [`tests/test_w06.py`](tests/test_w06.py) — 12-test de-hedging & anti-overclaiming regression suite
- [`tools/pack_check.py`](tools/pack_check.py) — Pure-text & AST stdlib preflight verifier
