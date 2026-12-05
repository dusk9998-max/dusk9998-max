# Hourly freshness watchdog

GitHub's hourly cron remains enabled as a backup. Successful runs can still be
hours apart because scheduled starts may be delayed or dropped. A separate hourly
Codex automation in the owner's chat checks the deployed public timestamp and runs:

```sh
python3 scripts/watchdog.py --dispatch
```

The check dispatches the existing `dragon.yml` workflow on `main` only when the
published stats are at least 60 minutes old and no refresh is active. Without
`--dispatch` it only reports freshness. Invalid stats or failed GitHub requests
stop the check instead of triggering blindly. Tests run in the existing PR CI.

The automation uses the owner's existing `gh` login; this repository stores no
credentials. A dedicated credential can instead be restricted to this repository
with Actions read/write permission. Codex must be available to execute this local
automation; it is not an always-on hosted scheduler or an hourly delivery guarantee.
The automation follows a dispatched run through deployment and checks that the
live timestamp advanced. A dispatch acknowledgement alone does not prove success.

To disable the watchdog, pause its hourly automation in Codex. The GitHub schedule
continues independently. No separate server or paid hosting is required.
