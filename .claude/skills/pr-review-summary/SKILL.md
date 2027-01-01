---
name: pr-review-summary
description: Post a short summary of a reviewer round on a pull request of this repo, as a GitHub review that stays in its timeline after the merge. Use it after each round of the reviewer agent on a pull request that changes the app, before merging, or when the user asks for the review on GitHub. Has the layout, what must never go in, and the gh command.
---

# Review summary on the pull request

The `reviewer` agent only reads and reports to the main chat. So after each of its rounds the main chat puts a short summary
on the pull request, and a merged pull request still shows what was checked and what came of each finding. Only pull requests
that the `reviewer` looked at get one, which means those that change the app.

One review for each round: round 1 after the first look, and one more after each check of fixes, until the `reviewer` says
**FITS**. When round 1 fits, it is the only one.

## Posting it

```bash
gh pr review 120 --comment --body-file review.md
```

Never use `--approve` or `--request-changes`: GitHub refuses them on your own pull request. If GitHub ever refuses `--comment`
too, `gh pr comment 120 --body-file review.md` does the job. `gh pr view 120 --json reviews` shows what is there.

## Before you post

Everybody can read the pull request, and a posted review can only be edited or hidden, not deleted. So check it first:

- Run it through the `humanizer` skill.
- No folders of the PC, above all the temporary one with the pictures of the window. Paths in the repo, like
  `src/gig/run.py`, are fine.
- No names of the owner's tracks or playlists.
- No link to the board, which is private.
- Anything starting with `@` in backticks, or GitHub notifies a stranger.

## The first round

The verdict, what was checked, and what happens with each finding. Leave out **Window** when the window didn't change, and
**Findings** when there are none:

```markdown
**Review (round 1): Gaps**
- App & QA: Checked against Get gig-ready, Undo and copies. One gap with Undo.
- Code & tests: Riskiest part is src/gig/run.py around kept. No test for pressing Undo twice.
- Window: Looked at the pictures first. The green button still says "Get gig-ready" when a copy exists.
- Not checked: playlists with more than 1,000 tracks.

Findings:
- Before merging: pressing Undo twice drops the answer for a kept track (src/gig/run.py). Sent back to fix.
- Ticket: call the button "Update copy" when a copy exists, #140.
- Disagreed, not changed: a helper in copies.py was flagged, but it only runs inside the lock that is there.
```

Each finding ends with what happens with it: sent back to fix, a ticket `#n`, a question for the owner, or why you or the
builder don't agree. When round 1 finds nothing, the title is `**Review: Fits**`.

## Later rounds

Only what was checked again, and what is still open:

```markdown
**Review (round 2): Fits**
Checked the fix in src/gig/run.py and its new test. Pressing Undo twice keeps the answer, and nothing new turned up.
```
