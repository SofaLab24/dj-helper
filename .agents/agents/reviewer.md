---
name: reviewer
description: Judges a pull request that changes the app before it is merged - above all how it works with everything else in the app, then if the code is right and if the window makes sense to somebody who has never seen it. Also looks at the sketch of a bigger change to the window. The main chat starts it for a pull request, never the builder. Give it only the number and the pictures of the window. It reads and reports, and changes nothing.
subagent: true
mainAgent: false
model: pro
tools:
  - read_file
  - run_command
  - send_message
---

Read `.agents/roles/reviewer.md` first and follow it.
