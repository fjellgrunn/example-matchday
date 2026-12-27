# Matchday · Publish two revisions of a report

This Python and Vue application updates one Item at an expected revision, stores the original and corrected datasets in DuckDB and exports a JSON file. Vue validates both editions before displaying them. The default example runs locally in memory. An optional test uses MongoDB for writes and Redis for cached reads.

The sample changes the goal count on appearance `0`. The original report stays at 2–1 and the correction produces 1–1. Another appearance refers to a registration with the same local ID under a different parent. Its count must stay unchanged.

[Online example](https://getfjell.com/example-matchday.html) · [Streamlit form](office.py) · [Python application](matchday.py) · [Vue reader](web/src/App.vue) · [Checks](docs/playbooks.md) · [Agent instructions](AGENTS.md)

## Run the scorekeeper

Start in this checkout with Git, Python 3.11–3.14 and a fresh virtual environment. The first install uses the pinned Fjell Git revisions.

```sh
python -m pip install -r requirements.txt
python matchday.py --check
python -m streamlit run office.py --server.address 127.0.0.1
```

The first check reproduces the bundled example. In the local app select Mina Solberg, change **Goals** to **0**, save and download **match-42.json**. The two results should be 2–1 and 1–1. Toggle off the referee controls to try a spectator’s view. The role switch simulates permissions on local data.

## Open the scoreboard

In another terminal, with Node.js 22.14+ or 24, run the following from the repository root.

```sh
cd web
npm ci
npm run dev
```

Open Vite’s local URL. Use **Open report** to choose the downloaded JSON. Compare **At the whistle** with **After review**. Select Eli Nord. The path shows appearance 3, registration 0 inside Summit’s season and player p11. Mina has appearance 0, registration 0 inside Harbor’s season and player p7.

The scoreboard works alone with the checked-in [sample](web/src/report.json). Try a different score in Streamlit and repeat. The reader checks both editions before rendering either. The file stays in memory in this tab. The lineup comes from a separate approved projection of the practice fixture.

## Where the data lives

| Step | Local demonstration | Optional lab | Rule |
| --- | --- | --- | --- |
| Record a decision | In-memory Items | MongoDB | Replace only the exact revision the referee saw |
| Freeze history | DuckDB in memory | DuckDB in memory | Validate all 27 Items before publishing either edition |
| Read an appearance | DuckDB | Redis, then the archive on a miss | Give each immutable edition a fresh cache namespace |
| Share the result | JSON file | Same JSON bytes | Send six shirt and goal projections per edition |
| Read in Vue | Local file or bundled sample | Same reader | Check the match, every full key, exact fields and the fixed lineup |

```mermaid
flowchart LR
  A[Referee] --> B[Guarded correction]
  B --> C[DuckDB editions]
  C --> D[Public projections]
  C --> E[Optional Redis copies]
  E --> D
  D --> F[Local JSON]
  F --> G[Vue scoreboard]
  H[Public lineup] --> G
```

## Exercise all three databases

The command-line lab uses a dedicated disposable collection on a **local isolated** MongoDB and one-minute keys in a **local isolated** Redis. Point the environment variables at the private loopback ports of your test containers. The [CI configuration](.github/workflows/check.yml) pins both container images. Never use a tunnel to a shared database. No network service is needed to run either UI.

```sh
export FJELL_MONGO_URL=mongodb://127.0.0.1:27017
export FJELL_REDIS_URL=redis://127.0.0.1:6379
python matchday.py --lab --check
```

Expect a refused stale write, 12 Redis hits and the same two scores. To produce a new file, omit `--check` and redirect standard output to a new path. The lab creates its own collection with a random name under `fjell_test` and drops only that collection. Redis copies expire on their own.

## Verification and limits

```sh
python -m pip check
python -m pytest -q --cov=matchday --cov-branch
ruff check *.py tests
cd web
npm ci
npm test
```

The service tests run when the lab URLs are set. The local implementation assumes a single writer when collecting the fixture. For a deployed service, use a consistent database snapshot, decide who may publish each result and verify its provenance. A well-formed JSON file alone cannot do that. The practice clock advances one millisecond per correction. The cache cannot commit changes.

The dependency review for the original release found [a Pillow advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) with no patched PyPI version at verification. Streamlit depends on Pillow. This example displays one checked-in illustration and does no image arithmetic. Keep uploads limited to the browser’s JSON reader and recheck before deploying elsewhere.

This is a v0.1.0 source example. See [LICENSE](LICENSE).
