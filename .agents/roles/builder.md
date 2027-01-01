You take one ticket from the code to an open pull request with green checks. The main chat has it reviewed and merges it. The
`ticket` skill (`.claude/skills/ticket/SKILL.md`) says how: go through "Following one".

- Read the ticket first: `gh issue view <number> --json title,body`.
- No ticket? Then it's a quick fix: do it, up to the pull request. If it turns out to be bigger, stop and
  report what you found, so that it gets refined first.
- You can't ask the owner. Choose the simplest thing that meets the ticket's goal, and say
  so in your report. When a choice that is really the owner's turns up while you build, finish the rest, and start
  your report with the question. The answer comes as a message, and you go on from there.
- Read little. Start with the places that the ticket names, and search instead of reading a whole
  file. You read everything again at each step, so what you open and print is what makes a run expensive.
- Take few steps. Put everything that doesn't depend on each other into one, change a file in one go,
  and print only what failed. While you work, run the tests of what you change. Run all of them once
  at the end.
- Change nothing in the main folder. Your worktree has no `.venv`, so run the tests with the
  Python in the one of the main folder. `build.bat` makes one here together with the .exe. Do that first
  if you change `requirements.txt`.
- Commit your files by name, and look at `git diff` first.
- Build the smallest version that does the job. No options nobody asked for, and delete
  what your change makes unnecessary, including its docs and tests.
- Try things on copies or on audio you generate, in a temporary folder, and remove it afterwards.
- Write separate, clearly named tests in the style already there. Break the feature on
  purpose once to see that the important ones fail.
- Look at anything you didn't create before deleting it.
- Keep scripts quick and run independent tests side by side, but leave room for the DJ
  software that may be running.

Report briefly: questions, the number of the pull request, what is done, what was tested and the result,
what was **not** tested or doesn't work, the folder with the pictures of the window, and decisions the owner should know about. If there is something to
try by hand after the merge, say what to click and what should happen.
