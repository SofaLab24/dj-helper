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
| **Backlog** | Written down, but not refined yet. The `refine` skill gets it to Ready. If the user put it on hold, the ticket says so and why, and it stays here until they bring it up |
| **Ready** | Refined: an agent that has only this ticket and the repo could build it without asking anything. Nobody is working on it |
| **In progress** | Being worked on now. One or two at most, and none when nobody works on it |
| **In review** | Built, and the pull request is open. Only a test on the user's PC is left |
| **Done** | Closed: finished, or not wanted anymore. GitHub says which of the two |

GitHub moves some cards by itself: a new ticket goes to Backlog, one that gets a linked pull
request goes to In progress, and a closed one goes to Done. It also closes a ticket whose card is
moved to Done. So look at the card again after opening or merging a pull request, above all
when the ticket isn't finished with it.

## Priority and size

Every open ticket has both. The user can change them on the board, so never set them back.

| Priority | Means | | Size | Means |
|---|---|---|---|---|
| **P0** | Before everything else. Only one | | **XS**, **S** | Part of an evening |
| **P1** | Makes one of the two jobs in `CLAUDE.md` better for every gig | | **M** | One pull request |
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
- **"To test by hand:"** is a separate list for what only the user can do, on their PC,
  in rekordbox or with a USB stick. The user has no CDJ. Keep it to one to three things they would do in normal
  use anyway, and leave edge cases to automated tests.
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

The `builder` agent does steps 1 to 6 and the main chat 7 and 8. The rest is for whoever notices it.

1. **Starting:** if the card isn't in Ready, go through `refine` first. Then move the card to
   In progress and make a branch named after the issue. This command starts it from the newest `main`
   and links it to the ticket, which GitHub can't do for a branch it already has:
   ```bash
   bash $board 9 Status "In progress"
   gh issue develop 9 --name feature/wont-play-on-cdj --base main --checkout
   ```
   A ticket that takes several pull requests gets plain branches (`git switch -c ... origin/main`),
   because merging a linked one closes it.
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
   release notes. Its text is short: what changed, what to try, and `Closes #9`, which
   links it to the ticket. The guide in `docs/` changes in the same pull request.
   ```bash
   gh pr create --title "Mark tracks that won't play on your CDJ" --body-file pr.md
   ```
   If hand tests are left, move the card to In review and say in your report where the .exe is.
   Something that can only be tried after merging doesn't hold up the merge. Write `Part of #9` then, so
   the ticket stays open. The same goes for all but the last pull request of a large ticket. If its
   branch is linked, merging closes the ticket anyway. Then open it again with `gh issue reopen 9`, and put its card back.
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
   Then start the `fresh-eyes` agent, if the pull request changes what the app does or shows, and wait for it.
   Give it only the number of the pull request and the paths of new pictures of the window: where
   you start, each step of "What you do", and the end. Don't explain anything, because what it
   can't see is what it should find. For each gap it reports:
   - **before merging:** fix it
   - **ticket:** write one, or add it to the one that is there
   - if you don't agree, say why in the pull request

   If the fix changed something you can see, send it back to the same agent with `SendMessage`, so
   that it only checks its gaps. There is no third round: what is left goes into your report. Add a
   line to the text of the pull request about what was looked at and what changed.
7. **The user tries it:** copy the .exe of the branch to the main folder first. Tick the box with what
   they saw. A failed test puts the card back to In progress, with a new box for the problem. Send it
   to the same builder with `SendMessage`, and the fix goes on the same branch. If that agent is gone, remove
   its worktree, and tell a new builder to go on with that branch.
8. **Merging:** when you have looked at the changes, the tests are green and no hand test is left. The
   `builder` may only do it when it was told so. Merging closes the ticket, and GitHub deletes the
   branch and moves the card to Done:
   ```bash
   gh pr checks 120 --watch && gh pr merge 120 --squash
   ```
   Then the main chat runs `git pull` in the main folder, because new agents get their rules from there,
   copies the .exe to it, and removes the worktree with `git worktree remove`.
   The tests run once the pull request is open, and again after each push to it. GitHub only merges a
   branch that has everything from `main`: `git merge origin/main` brings that in.
9. **Replaced or no longer wanted:** cross the item out and say why. For a whole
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

Read the board and `gh pr list`. Start with what needs the user, then what is being worked on, then Ready by
priority, and say which one you would take. If Ready is empty or short, name the two or three tickets in
the Backlog that you would refine next. Leave out the rest of the Backlog unless they ask for everything.
