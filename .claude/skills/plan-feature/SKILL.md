---
name: plan-feature
description: Plan a new feature or a change for this repo before building it - find out what the user is really after, walk through every step they would have to take, compare ways to do it, criticise the plan, prove the risky part, then split it into tickets and start. Use it when the user describes an idea ("I was wondering if...", "I'd like to be able to...", "I'm thinking about..."), complains that something is clunky or takes too many steps, asks for anything that takes more than one sitting, and before any change that adds a step, a setting or an install for the user, even a small one.
---

# Plan a feature

The user wants to open the app, point it at their music and get an answer. The first plan
is usually too big and thinks from the code's side. Building it anyway costs more than
planning twice.

## 1. Get the facts

- **The goal in the user's own words.** Copy their sentence to the top of the plan. Every
  later version is checked against that sentence, not against the ticket made from it.
- **How things are now, really.** Look at the real music folder, the installed rekordbox
  version, the formats in use. Read only. Don't plan for a state that you only assume.
- **What already exists.** Read the docs of rekordbox and the manuals of the players. The
  best feature is often something rekordbox can do already.
- Don't ask the user what you can check yourself.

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
ask for it now, not at the end.

## 7. Tell the user, briefly

Start with what they will do, as numbered steps. Then what was wrong with the first plan in a
line or two, the limits, and what couldn't be tested. Ask only about choices that are really
theirs. If they only asked to investigate, stop here and recommend one option.

## 8. Tickets

Split it by what can be finished and tested on its own, in the order it has to be
built. Often that is one ticket, rarely more than four. Write them with the `ticket`
skill, including what was decided against and why.

## 9. Start

- Start with the smallest version that is useful by itself.
- Give the building to the `builder` agent, one ticket at a time. Two builders can work at
  once when they change files in different folders, each in a worktree of its own.
- You read the code, so that the builder doesn't have to. The brief names the ticket, its branch
  and the user's steps, and then:
  - each place to change, as file, function and lines, and what it has to do afterwards
  - the functions it can use, with what they take and give back
  - the decisions already made, and what not to touch
  - the cases that have to work, each one as a test

  Leave out the code itself, or you write everything twice. The agent knows the general rules.
- Keep a run to about 20 steps and three files, and split what is larger. The guide and its
  pictures are a run of their own, because they need hardly any code.
- Leave the effort at medium, and the model on Opus. In tests of Opus 5.6, low effort was only 3%
  ([Zapier](https://zapier.com/benchmarks/claude-opus5_6-report)) to 11% cheaper per task, and one
  round that goes wrong costs more than that. Reading little and few steps save far more.
- Check the result yourself before ticking boxes: run the tests, look at the real window,
  read the changes. Then compare the steps that are really needed with the ones in the
  ticket. If there are more, it isn't finished.
