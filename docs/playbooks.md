# Verify the report and write conditions

## Compare one unchanged reference across editions

1. Start in the checked-in [report](../web/src/report.json). For each phase, select the appearance using match m42 and numeric ID 3.
2. Join to the approved [lineup](../web/src/lineup.json) by the same match appearance. Follow the registration’s complete key. Its locations are season 2026 followed by team summit.
3. Read the directory projection for `p11`. Its count stays at one in both editions. Repeat for appearance `0` and player `p7`. That count falls from one to zero.
4. Add the goals independently for each team. Compare the combined total with the DuckDB total. Keep the first edition when publishing the corrected result.

## Test the JSON reader

Run `python matchday.py --check`. Export a second practice score from Streamlit and open it locally in the scoreboard. Expect both editions to load. Reverse the order of the rows in a copy and confirm the result is unchanged. Change one parent to m43. Expect the whole file to fail and the prior display to clear.

Do not send event metadata, contact information, credentials or internal database addresses. If new public fields are needed, version the view, update both consumers and keep a test for the current format. Preserve an explicit listing of approved public associations.

## Test a failed correction

Use a fresh memory store and read one appearance. Save two corrections against that same observed Item. Exactly one should commit. Read the authoritative row again. A retry requires a fresh decision. Cache trouble may slow a read but must never count as a decision.

## Report the boundary

Identify the source revision, runtimes, store modes, test counts, observed scores, denied edit and rejected file. Document any untested service or browser. Use only synthetic examples and omit actual connection strings.
