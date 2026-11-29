---
name: guard-order-access
description: Maintain order and payment ownership checks. Use when editing ASP.NET Core endpoints, fixture data, the SQLite schema, or private order projections.
---

# Guard order access

- Resolve the demo customer on the server. Use parameters for both customer and order selectors. Join payment data on both owner and order ID.
- Use the same public missing-order result for an unknown order and a foreign order. Keep internal fixture identifiers out of the public DTO.
- Keep fixtures deterministic across restart and preserve exactly one in-transit order and one failed payment for the demo customer.
- Build the storefront, then run `python scripts/smoke.py` against the running demo.
