---
title: Team Overview
---

# The Bubble 9CAT Fantasy Basketball — Team Overview

```js
import * as Plot from "npm:@observablehq/plot";
```

```js
const teamStats = await FileAttachment("data/team_stats.csv").csv({typed: true});
const categoriesWon = await FileAttachment("data/categories_won.json").json();
const weeklyStats = await FileAttachment("data/weekly_stats.csv").csv({typed: true});
```

## Total Category Wins

How many weeks each team won each of the 9 categories.

```js
const NINE_CAT = ["PTS", "REB", "AST", "STL", "BLK", "TO", "FG%", "FT%", "3PTM"];

const heatmapRows = categoriesWon.flatMap(d =>
  NINE_CAT.map(cat => ({team: d.TEAM, cat, wins: d[cat] ?? 0}))
);

const teamOrder = categoriesWon
  .map(d => ({team: d.TEAM, total: NINE_CAT.reduce((s, c) => s + (d[c] ?? 0), 0)}))
  .sort((a, b) => b.total - a.total)
  .map(d => d.team);

display(Plot.plot({
  marginLeft: 160,
  marginRight: 80,
  color: {scheme: "reds", label: "Weeks Won", legend: true},
  marks: [
    Plot.cell(heatmapRows, {
      x: "cat",
      y: "team",
      fill: "wins",
      tip: true,
    }),
    Plot.text(heatmapRows, {
      x: "cat",
      y: "team",
      text: d => d.wins,
      fill: d => d.wins > 7 ? "white" : "black",
      fontWeight: "bold",
    }),
  ],
  x: {domain: NINE_CAT, label: null},
  y: {domain: teamOrder, label: null},
}));
```

## Weekly Category Performance

```js
const weeklyCat = view(Inputs.select(
  ["PTS", "REB", "AST", "STL", "BLK", "TO", "FG%", "FT%", "3PTM"],
  {label: "Category", value: "PTS"}
));
```

```js
const teams = [...new Set(weeklyStats.map(d => d.team))].sort();
const weeklyTeam = view(Inputs.select(["All", ...teams], {label: "Team", value: "All"}));
```

```js
const weeklyFiltered = weeklyTeam === "All"
  ? weeklyStats
  : weeklyStats.filter(d => d.team === weeklyTeam);

display(Plot.plot({
  width: 800,
  height: 400,
  color: {legend: weeklyTeam === "All"},
  marks: [
    Plot.line(weeklyFiltered, {
      x: "week",
      y: weeklyCat,
      stroke: "team",
      strokeWidth: 2,
    }),
    Plot.dot(weeklyFiltered, {
      x: "week",
      y: weeklyCat,
      fill: "team",
      r: 5,
      tip: true,
      channels: {Result: "result", Team: "team"},
    }),
  ],
  x: {label: "Week", tickFormat: d => `Wk ${d}`},
  y: {label: weeklyCat, grid: true},
}));
```

## Team Stats by Category

```js
const category = view(Inputs.select(
  ["PTS", "REB", "AST", "STL", "BLK", "TO", "FG%", "FT%", "3PTM"],
  {label: "Category", value: "PTS"}
));
```

```js
display(Plot.plot({
  marginLeft: 160,
  marks: [
    Plot.barX(teamStats, {
      x: category,
      y: "TEAM_NAME",
      sort: {y: category === "TO" ? "x" : "-x"},
      fill: "steelblue",
      tip: true,
    }),
    Plot.ruleX([0]),
  ],
  x: {label: `← ${category} ${category === "TO" ? "(lower is better)" : ""}→`},
  y: {label: null},
}));
```
