<script setup lang="ts">
import { computed, ref } from "vue";
import { useScoreboard, type Edition } from "./reader";

const teams = [
  { id: "harbor", name: "Harbor FC" },
  { id: "summit", name: "Summit FC" },
];
const phase = ref<Edition>("review");
const chosen = ref(0);
const { state, open, restore } = useScoreboard();
const rows = computed(() =>
  state.value.status === "ready" ? state.value[phase.value] : [],
);
const sides = computed(() =>
  teams.map((team) => {
    const squad = rows.value.filter((r) => r.team === team.id);
    return { ...team, squad, goals: squad.reduce((s, v) => s + v.goals, 0) };
  }),
);
const current = computed(() => rows.value.find((r) => r.id === chosen.value));
const original = computed(() =>
  state.value.status === "ready"
    ? state.value.whistle.find((r) => r.id === chosen.value)
    : null,
);
const final = computed(() =>
  state.value.status === "ready"
    ? state.value.review.find((r) => r.id === chosen.value)
    : null,
);
function begin() {
  chosen.value = 0;
  phase.value = "review";
}
function select(event: Event) {
  const el = event.currentTarget as HTMLInputElement;
  const file = el.files?.item(0);
  if (!file) return;
  el.value = "";
  begin();
  void open(file);
}
function sample() {
  begin();
  restore();
}
</script>

<template>
  <header>
    <a class="brand" href="https://getfjell.com/"
      ><img src="/fjell.svg" alt="" width="30" height="30" />Fjell</a
    >
    <span>Cup 2026</span>
    <a class="source" href="https://github.com/fjellgrunn/example-matchday"
      >View source
      <svg
        width="13"
        height="13"
        viewBox="0 0 16 16"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        aria-hidden="true"
      >
        <path d="M2 14L14 2M3 2H14V13" /></svg
    ></a>
  </header>
  <main>
    <div class="intro">
      <div class="headline">
        <p class="tag">Fjell Cup &nbsp; / &nbsp; 14 June 2026</p>
        <h1>Matchday</h1>
        <p>
          Compare the two rulings. Choose a player to see where the goal
          belongs.
        </p>
      </div>
      <img
        src="/match.webp"
        alt="A mountain stadium beside a fjord at sunset."
      />
    </div>
    <section class="tools" aria-label="Match report">
      <div class="controls">
        <label class="upload"
          >Open report<input
            type="file"
            accept=".json,application/json"
            @change="select"
            aria-label="Open report"
        /></label>
        <button
          v-if="state.status !== 'ready' || !state.sample"
          @click="sample"
        >
          Restore sample
        </button>
        <span v-if="state.status === 'ready'" role="status"
          >{{ state.sample ? "Sample report" : "Your local report" }} · Match
          42</span
        >
      </div>
      <div class="switch" aria-label="Report edition" role="group">
        <button
          :disabled="state.status !== 'ready'"
          :aria-pressed="phase === 'whistle'"
          @click="phase = 'whistle'"
        >
          At the whistle
        </button>
        <button
          :disabled="state.status !== 'ready'"
          :aria-pressed="phase === 'review'"
          @click="phase = 'review'"
        >
          After review
        </button>
      </div>
    </section>
    <div v-if="state.status === 'error'" role="alert" class="alert">
      <h2>That report doesn’t match this game.</h2>
      <p>
        Open an unmodified match-42.json file from the scorekeeper, up to 64
        KiB. No result has been loaded.
      </p>
    </div>
    <p v-else-if="state.status === 'loading'" role="status">
      Checking both editions…
    </p>
    <template v-else>
      <section
        class="board"
        aria-label="Scoreboard"
        aria-live="polite"
        aria-atomic="true"
      >
        <div class="club first">
          <svg aria-hidden="true" viewBox="0 0 64 74" width="56" height="65">
            <path
              fill="#c64b36"
              stroke="#ffc796"
              stroke-width="2"
              d="M3 3H61V34Q61 57 32 71Q3 57 3 34Z"
            />
            <path
              fill="#fff4bf"
              d="M30 12L10 40H30ZM34 18L53 40H34ZM13 44H51L44 52H20Z"
            /></svg
          ><strong>Harbor FC</strong>
        </div>
        <div class="tally">
          <span>{{ sides[0]?.goals }}</span
          ><small>–</small><span>{{ sides[1]?.goals }}</span>
        </div>
        <div class="club second">
          <strong>Summit FC</strong
          ><svg aria-hidden="true" viewBox="0 0 64 74" width="56" height="65">
            <path
              fill="#047d76"
              stroke="#a9edd5"
              stroke-width="2"
              d="M3 3H61V34Q61 57 32 71Q3 57 3 34Z"
            />
            <path fill="#f1f3d2" d="M7 45L25 16L32 28L39 19L57 45Z" />
            <path
              fill="#08665c"
              d="M14 44L25 26L38 45H33L25 35L19 45ZM35 33L39 27L50 44H44Z"
            />
          </svg>
        </div>
      </section>
      <div class="teams">
        <section
          v-for="team in sides"
          :key="team.id"
          :aria-label="team.name"
          :class="team.id"
        >
          <div class="titles tag">
            <span>{{ team.name }}</span
            ><span>Goals</span>
          </div>
          <button
            v-for="r in team.squad"
            :key="r.id"
            class="line"
            :aria-pressed="chosen === r.id"
            @click="chosen = r.id"
          >
            <span class="kit">{{ r.shirt }}</span><span>{{
              r.player.fields.name
            }}</span
            ><strong>{{ r.goals }}</strong>
          </button>
        </section>
      </div>
      <section
        class="trace"
        v-if="current && original && final"
        aria-live="polite"
      >
        <div class="summary">
          <p class="tag">Scoring record</p>
          <h2>{{ current.player.fields.name }}</h2>
          <p>
            At the whistle <b>{{ original.goals }}</b><span class="gap">/</span
            >After review <b>{{ final.goals }}</b>
          </p>
        </div>
        <div class="chain">
          <div>
            <span>Match 42</span><b>Appearance {{ current.id }}</b>
          </div>
          <div>
            <span>{{ current.team }} · 2026</span
            ><b>Registration {{ current.registration.pk }}</b>
          </div>
          <div>
            <span>Directory</span><b>Player {{ current.player.key.pk }}</b>
          </div>
        </div>
      </section>
    </template>
    <details>
      <summary>How do I make my own report?</summary>
      <p>
        Run the Python
        <a
          href="https://github.com/fjellgrunn/example-matchday#run-the-scorekeeper"
          >scorekeeper</a
        >. Save a goal count, download the JSON file and open it here. Both
        editions travel together. Your file stays in this browser.
      </p>
      <p>
        The public lineup fixes who took part. Each row is a Fjell appearance
        view with a match key, shirt and goal count. Following the registration
        distinguishes two players who both wear seven. A valid practice file
        proves its shape, never who issued it.
      </p>
    </details>
  </main>
  <footer>
    Fjell for Vue &nbsp; · &nbsp; Synthetic match &nbsp; · &nbsp; Read locally
  </footer>
</template>
<style src="./theme.css"></style>
