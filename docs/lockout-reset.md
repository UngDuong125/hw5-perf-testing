# Lockout reset steps

The SUT locks an account after repeated failed logins (`login_attempts`, `locked_until` = now + 3 min, see `backend/server.js`).

Why it did not trigger in these runs: every login uses the correct password from `data/users.csv`, so no failed attempt is counted.

If a run does trigger the lockout (for example after editing the plan to send wrong passwords), reset it before the next run:

1. Stop the SUT (it listens on port 3000).
2. Start it again with `node server.js` from the `backend` folder. `database.js` drops and recreates all tables and re-seeds on every start, so `login_attempts` and `locked_until` go back to empty.
3. Re-run the plan. The setUp thread group re-registers the 500 users from `data/users.csv`.

`scripts/run_scenario.ps1` does steps 1 and 2 automatically before every scenario, so each run starts from a clean database.

Alternative without a restart: wait 3 minutes for `locked_until` to expire.
