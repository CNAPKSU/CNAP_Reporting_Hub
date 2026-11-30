# Mockup audit, November 29, 2026

The 102-screen mockup (https://claude.ai/artifact/NeE7uMts19gofhLGHotwL9) was compared, screen by screen, with
the live app.

## How the comparison worked

1. The live app was rendered with the same fictional sample center. It was signed in as each of the same people, so
   1,214 pages were crawled.
2. Each mockup screen was matched to its live page.
3. Every heading, button, table column, label, link and note on the mockup screen was looked for on the live page.
4. For the screens rebuilt in the new design, the old and new templates were also compared, to find anything the
   new one never shows.

## What was missing, and the fix

| Gap | Screens | Fix |
|---|---|---|
| Year 6-9 site-visit averages never loaded on the live site, so no "Over Time" charts, no year-by-year means tables, and no past sessions on Results and Center results | 31, 32, 64, 83-99 | PR #37: the start command runs `import_aggregates` |
| Sign-in note: "Not at K-State? Use an emailed sign-in link…" | 1 | PR #38 |
| "How this page works" on Publications, talks, and grants | 36 | PR #38 |

## Present, but shown only when there is something to show

These are in the live templates and appear once the data exists:
- Helpful documents and "Your commitments, from your Statement of Work" on My tasks and Profile. They show once
  documents are uploaded.
- The February Current and Pending question. It shows in February.
- The answered-all and skipped counts on results. They show when someone has opted out.
- The NeuroSync speaker survey. It shows after a listed talk ends.

## Redesigned in the approved new design (Rounds 3-5): same information, new look

- Results summary: the three rings and the vertical answer bars became three figures and one horizontal bar with a
  legend.
- "On this page": the dot-and-line menu, by MW's decision on Nov 29.
- Wording: "reporting period" became "reporting session" everywhere, by MW's decision.

The admin pages (People, Projects and cores, Forms, Publications tabs and dashboards, Data checks, Audit log,
Emails, NeuroSync speakers) use the same templates as the mockup, with the new look applied over them.
