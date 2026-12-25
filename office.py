"""Local scorekeeper. Start with streamlit run office.py."""

import streamlit as st
from fjell_lib import MemoryStore
from fjell_streamlit import Access, ItemPanel, Status
from fjell_types import Item

from matchday import (
    APPEARANCES,
    INITIAL,
    MATCH,
    MODEL,
    ROOT,
    build_report,
    encode,
    lineup,
    revise,
    score,
)

st.set_page_config(page_title="Matchday · Fjell", page_icon="⚽")
state = st.session_state
if "desk" not in state:
    state.desk = MemoryStore(INITIAL)
    state.bundle = build_report(state.desk)[0]

desk = state.desk
intro, art = st.columns([1.55, 1], vertical_alignment="center")
with intro:
    st.caption("FJELL CUP   /   MATCH 42")
    st.title("Scorekeeper")
    st.write("The referee ruled out Mina’s goal. Change her count to zero and save the review.")
art.image(str(ROOT / "docs/whistle.webp"), width="stretch")

choices = {
    item["player"]["fields"]["name"] + " · " + item["team"].title(): MATCH.child(
        "appearance", item["id"]
    )
    for item in lineup()
}
label = st.selectbox("Appearance", list(choices))
key = choices[label]
official = st.toggle("Referee controls", value=True)
actor = "official" if official else "spectator"


def allow(access: Access) -> bool:
    return (
        access.scope == "cup"
        and access.actor == actor
        and access.key == key
        and access.key in APPEARANCES
        and access.key.parent() == MATCH
        and access.view == "report"
        and (access.operation == "read" or (official and access.fields == ("goals",)))
    )


def save(before: Item, after: Item) -> None:
    if before.key != key:
        raise PermissionError
    revise(desk, before, after, official=official)
    state.bundle = None


with st.container(border=True):
    st.caption("Whole goals from 0 to 30. Only the goal count is editable.")
    status = ItemPanel(MODEL, scope="cup", actor=actor).render(
        desk, key, "report", slot="review", allow=allow, editable=["goals"], save=save
    )
    if status == Status.STALE:
        st.button("Reload appearance")
if state.bundle is None:
    state.bundle = build_report(desk)[0]

first, second = st.columns(2)
for view, caption, col in (
    ("whistle", "At the whistle", first),
    ("review", "After review", second),
):
    a, b = score(state.bundle[view])
    col.metric(caption, f"{a} – {b}")
st.caption("Harbor FC vs Summit FC   ·   Practice session, simulated roles")
st.download_button(
    "Download match report",
    data=encode(state.bundle),
    file_name="match-42.json",
    mime="application/json",
    type="primary",
)
st.write(
    "Choose the downloaded JSON in the Vue scoreboard. The report contains only shirt and "
    "goal views with their match keys. No connection to this session is needed."
)
if st.button("Reset practice match"):
    del state.desk
    st.rerun()
