import assert from "node:assert/strict";
import test from "node:test";
import { effectScope } from "vue";
import { useScoreboard, maxBytes } from "../src/reader.ts";
import sample from "../src/report.json" with { type: "json" };

const tick = () => new Promise((r) => setImmediate(r));
function app(t) {
  const scope = effectScope();
  t.after(() => scope.stop());
  return scope.run(useScoreboard);
}
const file = (x) => new Blob([JSON.stringify(x)]);
test("review and whistle are matched by complete keys even if rows arrive out of order", async (t) => {
  const { state, open } = app(t);
  await tick();
  assert.equal(state.value.sample, true);
  assert.equal(state.value.whistle[0].goals, 1);
  assert.equal(state.value.review[0].goals, 0);
  const update = structuredClone(sample);
  update.review[0].fields.goals = 2;
  update.review.reverse();
  await open(file(update));
  await tick();
  assert.equal(state.value.sample, false);
  assert.equal(state.value.review[0].goals, 2);
  assert.equal(state.value.review[3].goals, 1);
  assert.equal(state.value.review[0].registration.pk, 0);
  assert.equal(state.value.review[3].registration.pk, 0);
  assert.notEqual(state.value.review[0].team, state.value.review[3].team);
});
test("a rejected import cannot show a stale score or a partial edition", async (t) => {
  const { state, open, restore } = app(t);
  for (const edit of [
    (doc) => delete doc.whistle,
    (doc) => (doc.extra = true),
    (doc) => (doc.format = "other"),
    (doc) => doc.review.pop(),
    (doc) => doc.whistle.pop(),
    (doc) => (doc.review[0].fields.extra = "private"),
    (doc) => (doc.review[0].key.pk = "0"),
    (doc) => (doc.review[0].key.pk = 199),
    (doc) => (doc.review[0] = doc.review[1]),
    (doc) => (doc.review[0].key.loc[0].lk = "m43"),
    (doc) => (doc.whistle[0].fields.goals = 0),
    (doc) => (doc.review[0].fields.shirt = 99),
    (doc) => (doc.review[0].fields.goals = 31),
    (doc) => (doc.review[0].fields.goals = -1),
    (doc) => (doc.review[0].fields.goals = true),
  ]) {
    const raw = structuredClone(sample);
    edit(raw);
    const pending = open(file(raw));
    assert.equal(state.value.status, "loading");
    await pending;
    await tick();
    assert.deepEqual(state.value, { status: "error" }, edit.toString());
    restore();
    await tick();
    assert.equal(state.value.status, "ready");
  }
});
test("reject invalid UTF-8, invalid JSON and oversized input before reading", async (t) => {
  const { state, open } = app(t);
  let reads = 0;
  for (const f of [
    new Blob([new Uint8Array([0xc3, 0x28])]),
    new Blob(["{"]),
    file(null),
    {
      size: maxBytes + 1,
      arrayBuffer() {
        reads++;
      },
    },
  ]) {
    await open(f);
    await tick();
    assert.equal(state.value.status, "error");
  }
  assert.equal(reads, 0);
});
test("restore and the latest file take precedence over delayed reads", async (t) => {
  const { state, open, restore } = app(t);
  let finish, fail;
  const slow = open({
    size: 15,
    arrayBuffer: () => new Promise((r) => (finish = r)),
  });
  restore();
  finish(await file({}).arrayBuffer());
  await slow;
  await tick();
  assert.equal(state.value.sample, true);
  const bad = open({
    size: 15,
    arrayBuffer: () => new Promise((_, reject) => (fail = reject)),
  });
  await open(file(sample));
  fail(new Error("old file"));
  await bad;
  await tick();
  assert.equal(state.value.sample, false);
});
