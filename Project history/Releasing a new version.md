# Releasing a new version

New work goes to the `test` branch first. Everyone's **Update** button follows `main`, except in copies with `"channel": "test"` in their `settings.json`.

1. On `test`, change the files and add an entry for the new version at the top of `Docs/Patch notes.txt`, and the same in `Project history/All patch notes.txt`.
2. Run `python tests/run.py`. It needs FFmpeg and must end with "ALL GOOD". On Linux or a Mac it also needs Chrome, for the page. On Windows it opens the real app instead, on a desktop that nobody sees, so nothing pops up. Run it on both if you can.
3. Run `python release.py 1.1` with the new version number. It checks the files and writes `manifest.json`. More test builds can keep the same number. (`manifest.json` also has a number that is 2 higher. `updater.py` explains it.)
4. Commit and push `test`, then `python release.py --verify test`. Test copies can update now.
5. To release it, bring `main` up to the same commit and push it, then `python release.py --verify`.
