#!/usr/bin/env node
/** Write the score changes derived from `data/history/*.json` into the matching scenarios. */

import { readdirSync, readFileSync, writeFileSync } from "node:fs";

import { historyFromData } from "../packages/core/src/index.ts";

const dataDir = new URL("../data/history/", import.meta.url);

for (const file of readdirSync(dataDir).filter((f) => f.endsWith(".json"))) {
  const history = historyFromData(JSON.parse(readFileSync(new URL(file, dataDir), "utf8")));
  const path = new URL(`../scenarios/${file}`, import.meta.url);

  // Edit the text, so that the hand-written formatting of the scenario stays as it is.
  const years = (values) => JSON.stringify(values).replaceAll(",", ", ").replaceAll(":", ": ");
  const gaps = Object.entries(history.gapChange).map(([dim, v]) => `      "${dim}": ${years(v)}`);
  const block = `\n  "history": {\n    "source": ${JSON.stringify(history.source)},\n    "gapChange": {\n${gaps.join(",\n")}\n    }\n  },`;
  const text = readFileSync(path, "utf8").replace(/\n {2}"history": \{[\s\S]*?\n {2}\},/, "");
  const anchor = '\n  "proxies": {';
  if (text.split(anchor).length !== 2) throw new Error(`${file}: cannot find where to insert history`);
  const next = text.replace(anchor, () => block + anchor);
  JSON.parse(next);
  writeFileSync(path, next);
  console.log(`scenarios/${file}: ${Object.keys(history.gapChange).join(", ")}`);
}
