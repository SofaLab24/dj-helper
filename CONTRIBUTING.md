# How to help

**Something doesn't work:** [report it](https://github.com/SofaLab24/dj-helper/issues/new?template=problem.yml).

**You have an idea:** [write an issue](https://github.com/SofaLab24/dj-helper/issues/new) and say what annoys you today. DJ Helper only does two things, getting a playlist ready for a gig and getting new tracks into a playlist, so an idea that helps with neither won't be built.

**You want to change the code:** open a pull request for a small fix, a mistake in the guide, or an existing open issue. For a new idea or anything else, write an issue first and wait for a yes before working on it, so that you don't build something that doesn't fit.

1. Fork the repo. [For developers](docs/development.md) says how to run the app and where things are.
2. Run the tests: `.venv\Scripts\python tests\run.py`. They make their own audio and their own library, so please don't add real tracks.
3. If the app does something different now, change its page in the guide too.

A pull request that changes, moves or deletes music files in a new way, writes anything else into the rekordbox library, or shortens the pauses on Soulseek won't be merged.

One person looks after DJ Helper, so an answer can take a while. What you add comes under the [GPL-3.0](LICENSE), like the rest.
