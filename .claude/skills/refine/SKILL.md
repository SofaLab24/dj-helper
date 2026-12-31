---
name: refine
description: Get an idea or a ticket of this repo ready to build - check what is true today, walk through every step the user would have to take, compare ways to do it, criticise the plan, prove the risky part, and write it down so that an agent can build it without asking anything. Use it when the user says "refine", describes an idea ("I was wondering if...", "I'd like to be able to...") or wants a ticket built that isn't in Ready, and before any change that adds a step, a setting or an install for the user, even a small one. The main chat doesn't do this itself, it starts the refiner agent.
---

# Refine an idea or a ticket

The user wants to open the app, point it at their music and get an answer. The first plan
is usually too big and thinks from the code's side. Building it anyway costs more than
planning twice.

If you are the main chat, stop here and start the `refiner` agent, as `CLAUDE.md` says. As an
agent you can't ask the user, so your questions go into your report. You take one idea or one ticket,
or two that belong together.
For a small one, many of these steps are a sentence or nothing at all.

## 1. Get the facts

- **The goal in the user's own words.** Copy their sentence to the top of the plan. Every
  later version is checked against that sentence, not against the ticket made from it.
- **How things are now, really.** Look at the real music folder, the installed rekordbox
  version, the formats in use. Read only. Don't plan for a state that you only assume.
- **What already exists.** Read the docs of rekordbox and the manuals of the players. The
  best feature is often something rekordbox can do already.
- **Is the ticket still true?** Check what it says against the code and what was merged since it was written.
  If it's done already or nobody needs it anymore, suggest closing it, and stop there. If it's on hold, stop too, unless
  the user asked for this very ticket.
- Don't ask the user what you can check yourself.

**Then stop for a moment: is it worth going on?** When the user only wants it if it's small and it isn't, or it clearly
doesn't pay off, write what you found into the ticket in a few lines, set the size and leave it in Backlog. Skip
the rest and say why in your report.

## 2. Walk through it as the user

Write down every click, from opening the app to the first moment it is useful: choosing a
file, a dialog, an export in rekordbox, a setting. Do it for:

- the first time
- an ordinary day, once they know the app
- the evening before a gig, in a hurry

Then ask of every step: **why does a person have to do this?** Could the app find it, or
remember it from last time?

"rekordbox doesn't allow it" is an answer only after you found the place in the docs that
says so **and** looked for a way around it. Write down both.

Look again when there are more than about three steps, or a setting that has to be right
before anything works.

## 3. Compare two or three ways

Make them really different, and let one be the way where the user does nothing or one thing,
even if it sounds impossible. For each: the user's steps, what has to be built, what
needs looking after later. Fewest steps for the user wins, unless it risks their music
files or their rekordbox library.

## 4. Fit it into the app

A feature can be fine by itself and still make the app worse. "Won't play" and "Find better
versions" were both planned with care, but nobody looked at them together. So the app
searched Soulseek for a better version of a WAV that was only too good for the player.

- **Go through what the app can do already:** the check, **Get gig-ready**, Soulseek,
  **Upgrade** and **Undo**, copies, new tracks, lists and sizes. What does each of them do with
  the tracks and files of the new feature, and is that what the user wants?
- **Read the open tickets and pull requests** (`bash .claude/skills/ticket/board.sh`, `gh pr list`). If one of them wants
  the same button, place or file, plan both together and say which comes first.
- **Look for what it can replace.** Widen a button, a list or a word that is there before you
  add one, and write down what goes away. If the window only gets fuller, plan it again.
- **Do the same thing the same way:** the same word, place and **Undo** as its closest relative.
- **Which of the two jobs does it serve?** They are at the top of `CLAUDE.md`. If it's neither,
  don't build it.
- **Sketch the whole window at its fullest moment,** with a search running, a track open and
  the new feature in it. If the window changes a lot, give pictures of the sketch to the
  `fresh-eyes` agent before you show it to the owner. It says what somebody thinks who has never
  seen it, and that costs less now than after building.

Do this again whenever the plan changes, also in the middle of building.

## 5. Pick it apart

- **On the screen:** which place in `docs/design.md` does it go to? If it needs a new tab, screen or
  setting, plan it again. Does anything technical show? Would a DJ know the word?
- **Without us:** can rekordbox do most of it?
- **Less:** what is left if you build only the part they asked for?
- **Bad days:** files that were moved or renamed, broken files, an old export, a USB stick
  that is pulled out, thousands of tracks.
- **Wrong answers:** what happens if the app says "fine" and it isn't, or the other way
  round? A track that fails at a gig is worse than one false alarm. Say "not sure" when
  it isn't sure.
- **Upkeep:** what breaks when rekordbox updates or a new player comes out?

## 6. Second plan, and prove the risky part

Fix what the review found. It should normally be smaller than the first.

Name the one assumption that would sink the plan if it were wrong, and try exactly that on a
copy **before** building the rest. If only the user can try it, make it a two-minute test and
report that now, not at the end.

## 7. Show how you understood it

The user should be able to choose by looking. Always make a sketch, also when nothing is left to ask:

- **The part of the window before and after,** with the names from `docs/design.md` and made-up tracks. When nothing
  changes on the screen, show with a short example what happens before and after.
- **For each question, two or three answers that are really different,** each with its own sketch or example.
  The one you would take comes first.
- **Looks are only worth a question** when a choice adds something to the window, takes something away, or changes
  where the user notices it. Otherwise take the sensible default and say so in your report.
- **A small change needs no picture,** a text sketch is enough. When a larger part of the window changes, make one HTML
  file under 512 KB, with its pictures next to it as files of their own, named by file name and not embedded. Put it into
  the folder in `ORCA_CHAT_SCRATCH_DIR`, or into a temporary one when that isn't set, never into the repo.
- **Quickest way to the real look:** copy `docs` and `src` to a temporary folder, change the page or a scene there, and run
  its `docs/pictures.py` with the Python of the main folder. It takes seconds, and the pictures are in `docs/pictures`.
- **Draw everything only once.** With an HTML page, the report only gives its path, and the ticket gets a short
  text sketch of the part that changes.

## 8. Write it down

Put it into the ticket with the `ticket` skill, or into a new one, with what was decided against and why. Keep
the user's own words, and add the text sketch, because the builder needs it.

Split what is too large by what can be finished and tested on its own, rarely into more than four. The first
one is the smallest version that is useful by itself. Only propose the split in your report: for each ticket the title,
"What you do" and the size, in the order they have to be built. Create them after the user has seen it.

Change no other ticket that is there: what it needs goes into your report. Set the size. If the ticket
has a priority, the user may have chosen it: suggest another one in your report, but don't change it.

It's **Ready** when an agent that has only this ticket and the repo could build it without asking anything:

- everything in it is true today, and everything from "Writing one" is there
- no question is open, and the user's answers are in it
- the tickets that it needs are done or Ready

Read it once more as that agent, then move the card to Ready. If a question has a sensible default, take it, and
name it in your report as something the user can overrule. With another question left, write it at the end of the
ticket and leave the card in Backlog. The answers come as a message. Put them in with the sketch that the user
chose, take out the others, and move the card then.

## 9. Report, briefly

The main chat passes it on to the user. Start with what they will do, as numbered steps, and the sketch.
Then the questions, only about choices that are really theirs, the defaults you took, and the split if
there is one. Then the limits, what couldn't be tested, and the numbers of the tickets with their columns. If they only asked to investigate, recommend one
option and write no ticket.

Don't build anything. That's for the `builder`.
