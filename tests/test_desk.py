import json
import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from fjell_core import Conflict
from fjell_lib import MemoryStore
from fjell_types import Invalid
from redis.exceptions import ConnectionError as Unavailable
from streamlit.testing.v1 import AppTest

import matchday as m


@pytest.fixture
def desk():
    return MemoryStore(m.INITIAL)


def test_both_zeroes_and_public_response(desk):
    before = m.required(desk, m.APPEARANCES[0])
    result = m.review(desk)
    assert result == json.loads((m.ROOT / "web/src/report.json").read_text())
    assert before.to_dict()["goals"] == 1
    assert m.required(desk, before.key).to_dict()["goals"] == 0
    people = m.lineup()
    assert people[0]["registration"]["pk"] == people[3]["registration"]["pk"] == 0
    assert people[0]["registration"]["loc"] != people[3]["registration"]["loc"]
    assert [people[i]["player"]["fields"]["name"] for i in (0, 3)] == [
        "Mina Solberg",
        "Eli Nord",
    ]
    for row in result["review"]:
        assert set(row) == {"format", "key", "view", "fields"}
        assert set(row["fields"]) == {"shirt", "goals"}


def test_official_cannot_edit_another_field_or_parent(desk):
    first = m.required(desk, m.APPEARANCES[0])
    with pytest.raises(PermissionError):
        m.revise(desk, first, first.with_fields(goals=0), official=False)
    other = m.required(desk, m.MATCH)
    with pytest.raises(PermissionError):
        m.revise(desk, other, other, official=True)
    for invalid in (
        first,
        first.with_fields(shirt=2),
        first.with_fields(goals=31),
        first.with_fields(goals=True),
        first.with_fields(goals=-1),
        first.with_fields(goals="2"),
    ):
        with pytest.raises(ValueError):
            m.revise(desk, first, invalid, official=True)
    assert m.required(desk, first.key) == first


def test_atomic_edit_race_and_reversal(desk):
    first = m.required(desk, m.APPEARANCES[0])

    def correct(i):
        try:
            m.revise(desk, first, first.with_fields(goals=i), official=True)
            return True
        except Conflict:
            return False

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(correct, [0, 2])) == 1
    second = m.required(desk, first.key)
    m.revise(desk, second, second.with_fields(goals=1), official=True)
    assert not correct(3)
    assert m.required(desk, first.key).to_dict()["goals"] == 1


def test_malformed_sheet_never_leaves_the_desk(desk):
    first = m.required(desk, m.APPEARANCES[0])
    for edit in [first.with_fields(shirt=44), first.with_fields(goals=31)]:
        desk.replace(first, edit)
        with pytest.raises(ValueError):
            m.build_report(desk)
        desk.replace(edit, first)
    desk.remove(first)
    with pytest.raises(ValueError):
        m.build_report(desk)


@pytest.mark.parametrize("fault", ["get", "create"])
def test_cache_outage_only_changes_hit_count(desk, fault):
    class Cache:
        def get(self, key):
            if fault == "get":
                raise Unavailable
            return None

        def create(self, value):
            raise Unavailable

    row, hit = m.from_edition(desk, m.APPEARANCES[0], Cache())
    assert row == m.AT_WHISTLE[m.APPEARANCES[0]] and not hit


def test_invalid_cache_does_not_count_as_a_miss(desk):
    class Damaged:
        def get(self, key):
            raise Invalid("invalid payload")

    with pytest.raises(Invalid):
        m.from_edition(desk, m.APPEARANCES[0], Damaged())


def test_guard_before_lab_connections(monkeypatch):
    for value in [
        "mongodb://127.0.0.1",
        "mongodb://db:27017",
        "mongodb://127.0.0.1:27017/app",
        "mongodb://127.0.0.1:27017/?x=y",
    ]:
        monkeypatch.setenv("FJELL_MONGO_URL", value)
        with pytest.raises(ValueError), m.lab():
            pytest.fail("Expected refusal")


@pytest.mark.skipif(not os.environ.get("FJELL_MONGO_URL"), reason="isolated lab only")
def test_real_services():
    with m.lab() as (store, client):
        assert m.review(store, client) == json.loads(
            (m.ROOT / "web/src/report.json").read_text()
        )


def test_office_submission_readonly_and_reset():
    app = AppTest.from_file(m.ROOT / "office.py", default_timeout=30).run()
    assert not app.exception
    assert app.number_input[0].value == 1
    app.number_input[0].set_value(0)
    app.button[0].click().run()
    assert app.success and [x.value for x in app.metric] == ["2 – 1", "1 – 1"]
    app.selectbox[0].select("Eli Nord · Summit").run()
    assert app.number_input[0].value == 1
    app.toggle[0].set_value(False).run()
    assert len(app.number_input) == 0
    app.button[-1].click().run()
    assert not app.exception
    assert [x.value for x in app.metric] == ["2 – 1", "2 – 1"]


@pytest.mark.parametrize("flag", ["--check", "--lineup", ""])
def test_exports_are_reproducible(monkeypatch, capsys, flag):
    monkeypatch.setattr("sys.argv", ["matchday.py"] + ([flag] if flag else []))
    m.main()
    out = capsys.readouterr().out
    if flag == "--check":
        assert "2-1 to 1-1" in out
    else:
        which = "lineup" if flag else "report"
        assert out == (m.ROOT / "web/src" / (which + ".json")).read_text()


def test_detect_stale_checked_in_files(tmp_path, monkeypatch):
    (tmp_path / "fixtures").mkdir()
    (tmp_path / "web/src").mkdir(parents=True)
    (tmp_path / "fixtures/cup.json").write_text("{}")
    (tmp_path / "web/src/cup.json").write_text("[]")
    (tmp_path / "web/src/report.json").write_text("{}")
    monkeypatch.setattr("sys.argv", ["matchday.py", "--check"])
    monkeypatch.setattr(m, "ROOT", tmp_path)
    with pytest.raises(SystemExit, match="domain differs"):
        m.main()
    (tmp_path / "web/src/cup.json").write_text("{}")
    with pytest.raises(SystemExit, match="Stale scoreboard report"):
        m.main()


@pytest.mark.parametrize(
    ("method", "message"), [("verify", "Incomplete edition"), ("total", "total differs")]
)
def test_invalid_totals_are_never_exported(desk, monkeypatch, method, message):
    monkeypatch.setattr(m.Edition, method, lambda *args: 0)
    with pytest.raises(ValueError, match=message):
        m.build_report(desk)


def test_mismatched_cached_result_is_rejected(desk, monkeypatch):
    def altered(*args):
        return next(responses)

    row = m.AT_WHISTLE[m.APPEARANCES[0]]
    responses = iter([(row, False), (row.with_fields(goals=2), True)])
    monkeypatch.setattr(m, "from_edition", altered)
    with pytest.raises(ValueError, match="Edition changed"):
        m.build_report(desk)


@pytest.mark.skipif(not os.environ.get("FJELL_MONGO_URL"), reason="isolated lab only")
def test_lab_smoke_command(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["matchday.py", "--lab", "--check"])
    m.main()
    assert "twelve Redis hits" in capsys.readouterr().out
