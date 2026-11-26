# FDE POC: JHC engagement

A proof of concept from a **role-play FDE exercise** (2026-11-12): a client call, then three business days to a
working app. Kept as JHC's public proof of work (2026-11-25): always framed as a proof-of-concept exercise on
synthetic data, built in three business days, exactly as it was. Current state lives in `docs/status.md`.

## Team OS

This repo carries engagement specifics only. Agents, policies, and shared skills live in the team operating
system: `~/jhc/jhc-agency`. Load `POLICIES.md` + your domain child file there at session start, per its
`CLAUDE.md`. Work about this engagement lives here, not there (D6).

## Engagement constraints (set by John, 2026-11-12)

- **Treat it as a client.** Folder structure, paths, docs, backlog and its own repo, like any JHC engagement
  (ADR `docs/adr/2026-11-12-run-the-poc-as-an-engagement.md`).
- **Two deliverables: the POC, and the record of how we built it.** John: "track every effort and deliver superb
  documentation of our process as well as POC itself in the repo." So the process docs (plans, ADRs, backlog,
  carry-forwards) are part of what the reviewers read, and `history/` is not split out before they see it.
- **The client is a role play.** Facts about the client come from John's account of the discovery session (`docs/meetings/`),
  never invented. Where we fill a gap with an assumption, the assumption is labeled as one.
- **Synthetic data only**, unless John says otherwise; built the way the podcast pipeline's `fixtures_gen` builds
  test episodes.

- **The message: efficiencies that add up, measured by Cost of Delay** (John, 2026-11-13). First impression is one
  request flowing through the system, showing where it's brittle or missing and what each wait costs. Not "a new
  master system that will fix everything." John: "multiple efficiencies adding up in your process over time."
  Every page and the POC itself carry this.

## Standing owners

| Area | Owner |
|---|---|
| Scope, acceptance criteria, this file | Angela |
| Calendar to the due date, carry-forwards | Anne |
| The client's voice (from the role play) | Nicola |
| Architecture, model calls, cost controls, the merge gate | Cesar |
| Backend and data | Pete |
| The screen | Nathan, with Jony on form |
| Synthetic data and the eval set | Jen |
| Privacy | Orly |
| The written recap and README | Lisa |
| Demo video, if the format calls for one | Henry |

## Calendar target (BP-1)

**Due Monday 2026-11-16** (John, 2026-11-12). Format and recipients to be confirmed by the reviewers.

## Background

Exercise prep, rehearsals and the cheat card live in `~/jhc/johnhiemstra/fde-exercise-prep/` (John's
own repo, PP-16). They are referenced here, not copied.

## Repo Map

```
docs/status.md       # The present tense: live, rollback, next, waiting on John
docs/carry-forward/  # Anne's session notes (PP-2)
docs/journal/        # Build journals, one folder per window: the detailed record to mine for client-facing docs
docs/plans/          # Approved plans, one file each
docs/backlog/        # Backlog
docs/adr/            # Decision records (PP-5)
docs/releases/       # What shipped, per version
docs/evidence/       # Screenshots and other evidence, dated, synthetic data only
docs/meetings/       # Evidence as received (the discovery account)
opportunities/       # Opportunities doc HTML + dated PDFs
proposals/           # jhc-proposal-kessler-poc-<date>.pdf
history/             # Our process material (shown to the reviewers here; see constraints)
```
