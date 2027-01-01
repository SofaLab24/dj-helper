---
name: ticket
description: Create, update, follow and close tickets on this repo's Kanban board, a GitHub project with the issues of this repo as its cards. Use it whenever work starts, changes, gets finished or gets postponed, when the user mentions an issue, ticket, todo, board or "what's left", asks for something bigger than a quick fix, or reports the result of a test, even if they don't say "ticket".
---

# Tickets

The [board](https://github.com/users/SofaLab24/projects/2) is how the user sees progress without
reading code or chat, and how a new session finds out what is going on. A card in the wrong
column is worse than no card, so move it in the same go as the work.

`board.sh`, next to this file, does that. In Git Bash:

```bash
board=.claude/skills/ticket/board.sh
bash $board                          # what is open, column by column
bash $board 9 Status "In progress"   # moves #9, and puts it on the board if it isn't there yet
bash $board 9 Priority P1            # the same for Size
```

## Columns

The column is the only place that says how far a ticket is. There are no labels for it.

| Column | Means |
|---|---|
| **Backlog** | Written down, but not refined yet. The `refiner` agent gets it to Ready. If the user put it on hold, the ticket says so and why, and it stays here until they bring it up |
| **Ready** | Refined: an agent that has only this ticket and the repo could build it without asking anything. Nobody is working on it |
| **In progress** | Being worked on now, up to the merge. One or two at most, and none when nobody works on it |
| **In review** | Merged into `main`, and ready for the user to try. The ticket is still open |
| **Done** | Closed: the user says that it works, there was nothing to try, or it isn't wanted anymore |

GitHub moves some cards by itself: a new ticket goes to Backlog, one that gets a linked pull
request goes to In progress, and a closed one goes to Done. It also closes a ticket whose card is
moved to Done. So look at the card again after opening or merging a pull request, above all
when the ticket isn't finished with it.

## Priority and size

Every open ticket has both. The user can change them on the board, so never set them back.

| Priority | Means | | Size | Means |
|---|---|---|---|---|
| **P0** | Before everything else. Only one | | **XS**, **S** | Part of an evening |
| **P1** | Makes one of the two jobs in `AGENTS.md` better for every gig | | **M** | One pull request |
| **P2** | Good to have, or for later | | **L**, **XL** | Several pull requests |

## Kinds

Every ticket has exactly one of these labels:

| Label | Means |
|---|---|
| `bug` | The app does something wrong, or something nobody would want |
| `feature` | The app can do something new |
| `maintenance` | Easier to use, to read or to work on, but nothing new |

## Writing one

First look for an existing ticket that covers it: `gh issue list --state all`.

- **Title:** the result someone would notice, not the technique. "See which tracks won't
  play on your CDJs", not "Add format compatibility module".
- **Start** with one or two sentences: what is annoying or missing today, and the goal.
- **"What you do:"** the numbered steps the user takes, from opening the app until it is
  useful, in as few steps as possible. Write them before any code. If you can't, or the
  list is long, it isn't refined yet. Leave the list out
  only when nothing changes for the user.
- **On the screen:** when it shows up in the window, say in which part, using the names in
  `docs/design.md`: left, top, middle, right or bottom. If it changes more than a text, add a
  sketch of that part, and say what goes away.
- **With the rest of the app:** what it changes for the features that are there, and which open
  tickets it touches. This is the result of "Fit it into the app" in `refine`.
- **Checkboxes** are results that can be checked, not steps to take. About 4 to 8. The last
  one is always the guide, with the page and what it has to say: "The guide says which
  players read FLAC (`docs/wont-play.md`)". Write "Nothing changes in the guide" instead
  when that's so.
- **"To test by hand:"** is a separate list for what only the user can do after the merge, on their PC,
  in rekordbox or with a USB stick. Say exactly what to click and what should happen. The user has no CDJ.
  Keep it to one to three things they would do in normal use anyway, and leave edge cases to automated tests.
- **Rules and warnings** ("never change a music file") aren't checkboxes, because nobody
  can ever tick them. Write them as a sentence.
- **Then** what the user should know: consequences, limits, and why this way if another
  way was the obvious one.
- **For building:** the places in the code that refining found, as file and function, and the cases that
  have to work, so that the builder doesn't search for them again. Leave out the code itself.
- **Last** the links: "Needs #9." "Takes over the button from #4."

One ticket is one thing that can be finished and tested by itself. Write it the way a
developer would jot it down, and check it with the `humanizer` skill. Put anything
starting with `@` in backticks, or GitHub notifies a stranger.

```bash
gh issue create --title "..." --label "feature" --body-file body.md
bash $board 51 Status Ready && bash $board 51 Priority P1 && bash $board 51 Size M
```

### For later

When the user only wants it written down, keep it short: their wish in their own words, what is annoying today, the
facts that are quick to find, and the tickets it touches. Add a label, a first guess at priority and size, and leave it in
Backlog. Don't plan it and don't ask anything. That comes when it gets refined.

## Following one

The `builder` agent does steps 1 to 6 and ends at the open pull request with green checks. The main chat does 7 to 9.

1. **Starting:** only a ticket in Ready gets built. Move the card to In progress and make a branch
   named after the issue, from the newest `main`:
   ```bash
   bash $board 9 Status "In progress"
   git fetch && git switch -c feature/wont-play-on-cdj origin/main
   ```
   Don't use `gh issue develop`: it links the branch, and merging a linked one closes the ticket.
2. **Something is done:** tick its box only after checking that it works. Below it, add
   an indented line in italics with the result or what was decided:
   ```markdown
   - [x] A track can be fake and unplayable at the same time
     *It keeps the red cross, and its format is red too.*
   ```
3. **Plans change:** go through "Fit it into the app" in `refine` again before you build
   on. Then edit the ticket so that it is true again. If the change also
   overrides something in another open ticket, fix that one too. Leave the text of closed
   tickets as it is, and correct only a wrong label there.
4. **More work turns up:** make a new ticket instead of stretching this one.
5. **Built:** rebuild the .exe from the branch and follow "What you do" once in it, from a
   fresh start. Say which steps couldn't be tried. An extra step is a bug. Then open the
   pull request. Its title is what a user of the app would notice, because it ends up in the
   release notes. Its text is short: what changed, what to try, and `Part of #9`, so that
   the ticket stays open after the merge. Write `Closes #9` only when the ticket is finished with it and there is
   nothing to try, like for a change to the tests or the build. The guide in `docs/` changes in the same pull request.
   ```bash
   gh pr create --title "Mark tracks that won't play on your CDJ" --body-file pr.md
   ```
   Check that "To test by hand" in the ticket is still right. The card stays in In progress until the merge.
6. **Look at the whole app again,** right after opening the pull request and once more before
   merging. Something else may have been merged since the branch began, and green tests only
   say that the branch works without it:
   ```bash
   git fetch && git log --oneline HEAD..origin/main
   gh pr list && bash $board
   ```
   If there is something new, read what it changed, bring it in with `git merge origin/main`, and go
   through "Fit it into the app" in `refine` for both together. Run the tests and look at the
   window again. If nothing is new, still use the finished feature next to the ones around it.
   If the window changes, put new pictures of it into a temporary folder outside the worktree: where you start, each step of
   "What you do", and the end. Name the folder in your report. Don't start the `reviewer` yourself.
7. **Reviewing:** when the pull request changes the app, start the `reviewer` agent. Give it only the number and
   the pictures, because what it can't see is what it should find. For each finding it says what to do:
   - **before merging:** send it back to the same builder. If that agent is gone, remove its worktree, and
     tell a new builder to go on with that branch
   - **ticket:** write one, or add it to the one that is there
   - **question for the owner:** ask it in the chat, with its sketches. It doesn't hold up the merge if the change
     works and is safe with either answer. Otherwise the pull request waits

   After the fixes, send the update to the same reviewer to look once more. There is no third round: tell the user what
   is left. Your own review is short: read the report, and look at the riskiest part of the changes
   and at the tests yourself. Without a reviewer, read all the changes.

   After each round, put a short summary of the review on the pull request, so that it stays there after the merge.
   The `reviewer` only reads, so you post it:
   ```bash
   gh pr review 120 --comment --body-file review.md
   ```
   Never use `--approve` or `--request-changes`: GitHub refuses them on your own pull request. A posted review can only be
   edited or hidden, not deleted, so check it first. Run it through the `humanizer` skill, and make sure there are no folders
   of the PC in it (above all the temporary one with the pictures), no names of the owner's tracks, no link to the board, and
   nothing starting with `@` outside backticks. Only pull requests that the `reviewer` looked at get a summary. Round 1 goes
   up after its first look, and a short round 2 after it checked the fixes. When round 1 finds nothing, it is the only one.

   Round 1 says what was checked and what happens with each finding: sent back to fix, a ticket `#n`, a question for the
   owner, or why you or the builder don't agree. Leave out **Window** when the window didn't change:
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
   Round 2 only says what was checked again:
   ```markdown
   **Review (round 2): Fits**
   Checked the fix in src/gig/run.py and its new test. Pressing Undo twice keeps the answer, and nothing new turned up.
   ```
8. **Merging:** when the tests are green, the review is fine and its summary is on the pull request (`gh pr view 120
   --json reviews`), merge without waiting for the user:
   ```bash
   gh pr checks 120 --watch && gh pr merge 120 --squash
   bash $board 9 Status "In review"
   ```
   GitHub only merges a branch that has everything from `main`: `git merge origin/main` brings that in, and the
   tests run again after the push. With nothing to try, the card goes to Done instead. With more pull requests to come,
   it stays in In progress.

   Then run `git pull` in the main folder, because new agents get their rules from there, and remove the worktree
   (with `git worktree remove`, or through your orchestrator if it created the worktree). If the app changed, run `build.bat` in the main folder, so that the user tries exactly what is
   in `main`, with everything that was merged. If the app is open, ask, and don't close it.
9. **The user tries it:** tell them what to click and what should happen. Tick the box with what they saw. When they
   say that it works, move the card to Done, which closes the ticket. A failed test puts it back to In progress, with
   a new box for the problem, and a `builder` makes the fix in a new pull request. Fix `main` or take the
   change back before the next release.
10. **Replaced or no longer wanted:** cross the item out and say why. For a whole
    ticket, close it with the reason or a link to its
    successor: `gh issue close 9 --reason "not planned" --comment "Replaced by #12."`
    Don't delete text silently.

Comments are for one short note per milestone. The description is the current truth.

To edit a description, fetch it, change the file, send it back. Fetch it fresh each
time, because the user edits tickets too:

```bash
gh issue view 9 --json body --jq .body > /tmp/9.md
gh issue edit 9 --body-file /tmp/9.md
```

## "What's next?" and "What's left?"

Read the board and `gh pr list`. Start with what is in In review and how to try it. Then comes what else needs the
user, what is being worked on, and Ready by priority. Say which one you would take. If Ready is empty or short, name the two or three tickets in
the Backlog that you would refine next. Leave out the rest of the Backlog unless they ask for everything.
