# Carry-forward 2026-11-26 17:00: the public copy and guest sign-in (Angela)

**Landed.** The clean public copy of the POC (history kept, names removed: `~/jhc/curation/fde-poc`, remote
`jhcreative/fde-poc`, private). v0.2.0 live: guest sign-in per role, Claude caps per visitor and overall, the nightly
reset, the deck with no passwords (`docs/releases/v0.2.0.md`).

**Open.** The Anthropic key is refused (401) on the box and locally: Claude drafting is down, and the rules draft
every request, labelled. A new key is John's. After it, check-live should read 10 of 10, and the repo can go public.
Then W3 to W5 (the plan: `~/jhc/jhc-agency/docs/prd/ai-enablement/kessler-proof-reader-journey-DRAFT-v0.1.md`).

**Learned.** The deck's `common.css` and `components.css` are gitignored (copied from the writer kit), so a fresh clone
renders the deck unstyled. Copy them into `docs/flow/deck/` before `assemble.py`. A post-deploy check that asks for
a Claude draft found a dead key that a health check never would.
