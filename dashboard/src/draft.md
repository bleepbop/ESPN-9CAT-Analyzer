---
title: Draft Performance
---

# Draft Performance

Evaluating draft picks based on current (December) rankings. Pre-draft rank comes from the average of Yahoo, ESPN, and Fantrax pre-season projections. Current rank is computed
from in-season per-game stats using 9CAT z-scores (how many standard deviations a player is from the average player on a roster). So basically the more positive the better, and the more negative... not great.

**Players above the diagonal outperformed draft expectations. Below = belongs on the kings.**

```js
import * as Plot from "npm:@observablehq/plot";
```

```js
const draft = await FileAttachment("data/draft_performance.csv").csv({typed: true});
const ranked = draft.filter(d => d.CURRENT_RANK && d.PREDRAFT_RANK);
```

```js
const teams = [...new Set(draft.map(d => d.TEAM))].sort();
const selectedTeam = view(Inputs.select(["All", ...teams], {label: "Filter by team", value: "All"}));
```

```js
const filtered = selectedTeam === "All" ? ranked : ranked.filter(d => d.TEAM === selectedTeam);
const maxRank = Math.max(...ranked.map(d => Math.max(d.PREDRAFT_RANK, d.CURRENT_RANK)));

display(Plot.plot({
  grid: true,
  width: 800,
  height: 600,
  color: {legend: true, domain: teams},
  marks: [
    Plot.line([[1, 1], [maxRank, maxRank]], {stroke: "#ddd", strokeDasharray: "5,4"}),
    Plot.text([{x: maxRank * 0.6, y: maxRank * 0.5}], {
      x: "x", y: "y",
      text: ["↑ outperformed"],
      fill: "#aaa",
      rotate: 42,
      fontSize: 11,
    }),
    Plot.dot(filtered, {
      x: "PREDRAFT_RANK",
      y: "CURRENT_RANK",
      fill: "TEAM",
      r: 6,
      opacity: 0.85,
      tip: true,
      channels: {Player: "PLAYER", "Z-Score": "TOTAL_Z", Round: "ROUND"},
    }),
    Plot.text(filtered.filter(d => d.CURRENT_RANK <= 40 || d.PREDRAFT_RANK <= 25), {
      x: "PREDRAFT_RANK",
      y: "CURRENT_RANK",
      text: "PLAYER",
      dy: -10,
      fontSize: 10,
      fill: "#333",
    }),
  ],
  x: {label: "Pre-Draft Rank →"},
  y: {label: "↑ Current 9CAT Rank (lower = better)", reverse: true},
}));
```

## All Draft Picks

```js
display(Inputs.table(
  selectedTeam === "All" ? draft : draft.filter(d => d.TEAM === selectedTeam),
  {
    columns: ["TEAM", "PLAYER", "ROUND", "PICK", "PREDRAFT_RANK", "CURRENT_RANK", "TOTAL_Z"],
    header: {
      PREDRAFT_RANK: "Pre-Draft Rank",
      CURRENT_RANK: "Current Rank",
      TOTAL_Z: "Z-Score",
    },
    sort: "PICK",
    width: {PLAYER: 180, TEAM: 160},
  }
));
```
