# Working on Matchday

Choose this example to trace a correction between Python and Vue, especially when two local identifiers collide. A single static list has no need for the three-store lab. The [README](README.md) distinguishes local practice from the disposable lab.

- Read the [domain](fixtures/cup.json), [desk](matchday.py) and [playbooks](docs/playbooks.md). Keep ownership and references separate. The appearance belongs to the match, references the historical registration and reaches the player through that registration.
- Keep the single-writer assumption explicit. Only goals are editable. Preserve conditional replacement and reject old values even when the goal count changes back.
- Project before export. Do not relax the complete-page checks or restore an earlier result while a replacement is loading. Check the declared shirt, goals and match for both editions.
- Test with synthetic data. Use only isolated loopback services, never a shared environment. Never log secrets, real identifiers or records.
- Run the commands below from a clean checkout. The two service tests require the isolated lab described in the README. Report any skips and check the browser handoff manually when UI behavior changes.

```sh
python -m pip install -r requirements.txt
python -m pip check
python -m pytest -q --cov=matchday --cov-branch
python matchday.py --check
ruff check *.py tests && ruff format --check *.py tests
cd web && npm ci && npm test
```

Return exact checks, revision and any remaining limits. No publication or infrastructure changes are part of the test procedure.
