---
name: verify-shop-demo
description: Verify the local integration and public CI. Use when changing Docker Compose, writing regression tests, or checking readiness for a release.
---

# Verify shop demo

- Run `python -m unittest discover -s assistant/tests`, then `docker compose up --build --wait` and `python scripts/smoke.py --check-compose`.
- Compare foreign and unknown order responses. Check that caller-supplied account context cannot change the selected customer.
- Confirm one failed payment, one in-transit order, and bilingual chat. Require both evidence types for a mixed query.
- Recreate the storefront and rerun the smoke test to verify the retained volume. Report exact failures and which environment was verified.
