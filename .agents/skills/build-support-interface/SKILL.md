---
name: build-support-interface
description: Build and verify the storefront UI. Use when editing order cards, filters, the support chat, citations, or responsive styles.
---

# Build support interface

- Use the existing design and CSS tokens in `store/wwwroot/`. Keep order status and support chat visible without distracting navigation.
- Use the same-origin API for orders and messages. Insert returned text as text and constrain citation links to supported destinations.
- Give buttons accessible names, preserve keyboard navigation, and make loading and empty states legible.
- Check a narrow and wide viewport, an order filter, a suggested question, and an expanded citation or tool trace.
