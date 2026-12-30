---
name: ticket
description: Create, update, follow and close tickets on this repo's task board, which is GitHub issues used like a Kanban board. Use it whenever work starts, changes, gets finished or gets postponed, when the user mentions an issue, ticket, todo, board or "what's left", asks for something bigger than a quick fix, or reports the result of a test, even if they don't say "ticket".
---

# Tickets

The board is how the user sees progress without reading code or chat, and how a new
session finds out what is going on. A ticket that says something untrue is worse than
no ticket, so update it in the same go as the work.

## Columns

Every ticket has exactly one of these labels, closed ones too.

| Label | Means |
|---|---|
| `todo` | Next, not started |
| `in progress` | Being worked on now |
| `needs testing` | Built, and the pull request is open. Only a test on the user's PC is left |
| `to refine` | Not thought through yet. Leave it alone until the user brings it up, then plan it with `plan-feature` before it becomes `todo` |
| `done` | Closed: finished |
| `rejected` | Closed: not wanted anymore, or replaced before it was built |

GitHub's own issue statuses (the green "Backlog" button) are a preview and aren't used here.

## Kinds

Every ticket also has exactly one of these:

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
  list is long, it isn't planned yet: go through `plan-feature` first. Leave the list out
  only when nothing changes for the user.
- **On the screen:** when it shows up in the window, say in which part, using the names in
  `docs/design.md`: left, top, middle, right or bottom. If it changes more than a text, add a
  sketch of that part, and say what goes away.
- **With the rest of the app:** what it changes for the features that are there, and which open
  tickets it touches. This is the result of "Fit it into the app" in `plan-feature`.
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
- **Last** the links: "Needs #9." "Takes over the button from #4."

One ticket is one thing that can be finished and tested by itself. Write it the way a
developer would jot it down, and check it with the `humanizer` skill. Put anything
starting with `@` in backticks, or GitHub notifies a stranger.

```bash
gh issue create --title "..." --label "todo" --label "feature" --body-file body.md
```

## Following one

1. **Starting:** check that "What you do" is there and still what the user asked for, then
   switch the label to `in progress` and make a branch named after the issue. This command
   starts it from the newest `main` and links it to the ticket, which GitHub can't do for a
   branch it already has:
   ```bash
   gh issue edit 9 --remove-label todo --add-label "in progress"
   gh issue develop 9 --name feature/wont-play-on-cdj --base main --checkout
   ```
2. **Something is done:** tick its box only after checking that it works. Below it, add
   an indented line in italics with the result or what was decided:
   ```markdown
   - [x] A track can be fake and unplayable at the same time
     *It keeps the red cross, and its format is red too.*
   ```
3. **Plans change:** go through "Fit it into the app" in `plan-feature` again before you build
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
   If hand tests are left, switch to `needs testing` and tell the user that the .exe in the
   project folder is the one to try. Something that can only be tried after merging doesn't
   hold up the merge. Write `Part of #9` then, so the ticket stays open. The same goes for
   all but the last pull request of a large ticket. The linked branch still
   closes the ticket when it is merged, so open it again: `gh issue reopen 9`.
6. **Look at the whole app again,** right after opening the pull request and once more before
   merging. Something else may have been merged since the branch began, and green tests only
   say that the branch works without it:
   ```bash
   git fetch && git log --oneline HEAD..origin/main
   gh pr list && gh issue list --label "in progress"
   ```
   If there is something new, read what it changed, bring it in with `git merge origin/main`, and go
   through "Fit it into the app" in `plan-feature` for both together. Run the tests and look at the
   window again. If nothing is new, still use the finished feature next to the ones around it.
   Then hand it to the `fresh-eyes` agent, if the pull request changes what the app does or shows.
   Give it only the number of the pull request and the paths of new pictures of the window: where
   you start, each step of "What you do", and the end. Don't explain anything, because what it
   can't see is what it should find. For each gap it reports:
   - **before merging:** fix a small one yourself and give the others to the `builder` in one go
   - **ticket:** write one, or add it to the one that is there
   - if you don't agree, say why in the pull request

   If the fix changed something you can see, send it back to the same agent with `SendMessage`, so
   that it only checks its gaps. There is no third round: ask the owner about what is left. Add a line to the text of the pull
   request about what was looked at and what changed.
7. **The user reports a test:** tick that box with what they saw. A failed test puts
   the ticket back to `in progress`, with a new box for the problem. The fix goes on the
   same branch.
8. **Merging:** when the tests are green and no hand test is left. Merging closes the
   ticket, so only its label has to follow:
   ```bash
   gh pr checks --watch && gh pr merge --squash --delete-branch
   gh issue edit 9 --remove-label "needs testing" --remove-label "in progress" --add-label done
   ```
   The tests only run after a push that changes the code, and `gh pr checks` only looks at
   the last push. If it finds nothing, look at the last run of the branch, which has to be
   green: `gh run list --branch feature/wont-play-on-cdj --limit 1`. A pull request with
   nothing but docs has no run at all and can be merged.
9. **Replaced or no longer wanted:** cross the item out and say why. For a whole
   ticket, switch the label to `rejected` and close it with the reason or a link to its
   successor: `gh issue close 9 --reason "not planned" --comment "Replaced by #12."`
   Don't delete text silently.

Comments are for one short note per milestone. The description is the current truth.

To edit a description, fetch it, change the file, send it back. Fetch it fresh each
time, because the user edits tickets too:

```bash
gh issue view 9 --json body --jq .body > /tmp/9.md
gh issue edit 9 --body-file /tmp/9.md
```

## "What's left?"

Read the board, then check it against the code before answering. Sort by who has to act:
what needs the user, what can be done now, what waits. Leave out `to refine` unless they
ask for everything.
