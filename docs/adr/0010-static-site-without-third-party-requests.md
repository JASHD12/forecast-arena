# 0010. A static site with no third-party requests

Status: accepted · Date: 2026-11-12 · Source: [`DECISIONS.md`](../project/DECISIONS.md)

## Context

The site must be cheap, fast, private and auditable, and it shows no personal data (S12).

## Decision

Static HTML built from the ledger and published on GitHub Pages. No cookies, no third-party scripts or fonts; a content security policy enforces it and a test checks it.

## Consequences

Interactive parts (game, SQL explorer, chat) run in the browser on files served by the site itself.

## Code and tests

- [`src/arena/site/build.py`](../../src/arena/site/build.py)
- [`tests/unit/test_site_pages.py`](../../tests/unit/test_site_pages.py)
