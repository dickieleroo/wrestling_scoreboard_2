# Wrestling league scoreboard

Retro scoreboard for DropTheBelt league 5781. League pages need a login, but show
results are public, so `update.py` works out the standings from your rosters plus
those results. No DropTheBelt password is needed.

## Add teams after the draft

Edit `data/rosters.json`:

    "teams": [
      {"name": "Team one", "wrestlers": ["Cody Rhodes", "Finn Bálor"]},
      {"name": "Team two", "wrestlers": ["Otis"]}
    ]

A misspelt wrestler, or one on two teams at once, stops the update with a message.

## Change the champion

Edit `champion` in `data/rosters.json`.

## Record a trade

Keep the dropped wrestler so their earlier points still count. `to` is the last
show date that counts for the team, `from` is the first:

    {"name": "Otis", "to": "2027-01-10"},
    {"name": "Penta", "from": "2027-01-11"}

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
