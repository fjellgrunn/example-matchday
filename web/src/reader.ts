import { computed, shallowRef } from "vue";
import { useFjellPage, type Projection } from "@fjell/vue";
import model from "./cup.json" with { type: "json" };
import people from "./lineup.json" with { type: "json" };
import sample from "./report.json" with { type: "json" };

export type Edition = "whistle" | "review";
const allowed = ["format", "whistle", "review"];
const match = { kt: "match", pk: "m42" };
export const maxBytes = 64 * 1024;
type Pending = {
  whistle: unknown;
  review: unknown;
  revision: number;
  sample: boolean;
};

function sheet(rows: readonly Projection[], phase: Edition) {
  if (rows.length !== people.length) return null;
  // The roster, shirts and first result are fixed by this specific fixture.
  // A row's position in the file has no meaning.
  return people.map((person) => {
    const row = rows.find((r) => r.key.pk === person.id);
    if (
      !row ||
      row.fields.shirt !== person.shirt ||
      typeof row.fields.goals !== "number" ||
      row.fields.goals > 30 ||
      (phase === "whistle" && row.fields.goals !== person.goals)
    )
      throw new Error("The lineup changed");
    return { ...person, goals: row.fields.goals };
  });
}

export function useScoreboard() {
  const request = shallowRef<Pending | null>(null);
  const failed = shallowRef(false);
  let revision = 0;
  function page(phase: Edition) {
    const { state } = useFjellPage(
      model,
      () =>
        request.value
          ? {
              context: "local-" + request.value.revision,
              kind: "appearance",
              parent: match,
              view: "report",
              limit: people.length,
            }
          : null,
      async () => request.value?.[phase],
    );
    return state;
  }
  const whistle = page("whistle");
  const review = page("review");
  const state = computed(() => {
    if (
      failed.value ||
      whistle.value.status === "error" ||
      review.value.status === "error"
    )
      return { status: "error" } as const;
    if (!request.value || !whistle.value.data || !review.value.data)
      return { status: "loading" } as const;
    try {
      const first = sheet(whistle.value.data, "whistle");
      const next = sheet(review.value.data, "review");
      if (!first || !next) return { status: "error" } as const;
      return {
        status: "ready",
        sample: request.value.sample,
        whistle: first,
        review: next,
      } as const;
    } catch {
      return { status: "error" } as const;
    }
  });
  function restore() {
    failed.value = false;
    request.value = { ...sample, revision: ++revision, sample: true };
  }
  async function open(file: Pick<Blob, "size" | "arrayBuffer">) {
    const mine = ++revision;
    request.value = null;
    failed.value = false;
    try {
      if (file.size > maxBytes) throw new Error();
      const bytes = await file.arrayBuffer();
      if (mine !== revision) return;
      const input = JSON.parse(
        new TextDecoder("utf-8", { fatal: true }).decode(bytes),
      );
      if (
        !input ||
        input.format !== "fjell.matchday/1" ||
        Object.keys(input).length !== 3 ||
        !Object.keys(input).every((k) => allowed.includes(k))
      )
        throw new Error();
      request.value = { ...input, revision: mine, sample: false };
    } catch {
      if (mine === revision) failed.value = true;
    }
  }
  restore();
  return { state, open, restore };
}
