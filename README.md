# Wrestling league scoreboard

Retro scoreboard for DropTheBelt league 5781. `update.py` logs in to read teams,
rosters, trades and official totals from the league page, then adds up points by
show from the public results. The official totals decide the standings; a warning
appears in the run when the shows don't add up to them.

The login comes from two repository secrets, `DTB_USERNAME` and `DTB_PASSWORD`.
Update them if the DropTheBelt password changes. `data/wrestlers.json` holds
every wrestler's points, used for the undrafted list. `data/rosters.json` is rewritten
by each run. Without the secrets, the last saved rosters are used.

## When it updates

- Every day at 9:15 AM Pacific (`daily.yml`).
- Every 15 minutes on Friday, Saturday and Monday evenings (`show-night.yml`).
- Up to every half hour otherwise (`scoreboard.yml`). GitHub skips many of these.
- Whenever you press Run workflow on Scoreboard in the Actions tab.

## Change the champion

Edit `champion` in `data/rosters.json`.

## Put it online

1. In the repository's Settings, Pages, set Source to "GitHub Actions".
2. Run the Scoreboard workflow, or wait for its next scheduled run.

## Run locally

    python3 update.py
    python3 -m http.server     # then open http://localhost:8000
    python3 -m unittest discover tests

Press start rings the bell and plays the tune and a short match, then Log in goes to `#scores` and reloads the
latest saved scores. Log in is only a button: there are no accounts, and it does
not make `update.py` run.

`#demo` on the page shows made-up scores.
