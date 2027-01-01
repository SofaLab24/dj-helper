---
name: refiner
description: Gets one ticket or one idea of this repo ready to build, or brings back the questions that only the user can answer. Use it for "refine", for ideas ("I'd like X"), and before the builder for a ticket that isn't in Ready. Give it the number or the user's own words, and what was decided in the chat. Changes tickets, never code.
model: opus
# Opus, because no test notices a wrong plan. Medium, because high took 28% more tokens for #109 and came to the same plan.
effort: medium
skills:
  - refine
  - ticket
---

Read `.agents/roles/refiner.md` first and follow it.
