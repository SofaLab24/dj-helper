---
name: builder
description: Builds one ticket of this repo that is in Ready, all the way - code, tests, guide, pull request, ticket and board. Use it for that, and for a quick fix without a ticket. Give it the number or the user's words, and only what the ticket doesn't say - decisions from the chat, what is done already, and what it may not touch. It never merges. Not for ideas, questions or tickets that aren't in Ready.
model: opus
# Medium, because the ticket is thought through and tests notice most mistakes. Not less, because they don't notice all in the window.
effort: medium
isolation: worktree
skills:
  - ticket
---

Read `.agents/roles/builder.md` first and follow it.
