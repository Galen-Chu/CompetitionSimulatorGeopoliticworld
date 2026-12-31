# CompetitionSimulatorGeopoliticworld · 多極與雙極地緣政治競爭模擬架構 (`v2.0`)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Node.js](https://img.shields.io/badge/Node.js-%3E%3D22.6-339933.svg)](package.json)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776ab.svg)](scripts/requirements.txt)

一個**純邏輯與視圖解耦（UI-agnostic）**、可插拔劇本的**多極／雙極大國競爭數據模型與模擬引擎**。

同時面向三大應用場景：
1. **真實世界地緣政治與歷史回測（方向 A）**：追蹤「中美博弈（2022–2030）」、「美蘇冷戰 1.0（1947–1991）」與「美日半導體貿易戰（1980–1995）」，內建免金鑰公開硬數據排程自動更新與**無洩漏閉環後設校正（冷戰 RMSE `-9.41%`、美日 `-10.76%`）**。
2. **可玩策略遊戲模組與跨引擎 SDK（方向 B）**：內建 [`SimulationSession`](packages/core/src/session.ts) 回合狀態機、**7 張行動點（AP）戰略卡牌與 5 種終局勝利條件（[`game_rules.ts`](packages/core/src/game_rules.ts)）**、網頁端 **「大戰略對決模式」**，以及供 Python / Unity / Godot 串接的 **JSON-Lines Stdio RPC 橋接器（[`scripts/engine_bridge.mjs`](scripts/engine_bridge.mjs)）**。
3. **多極板塊、二階供應鏈傳導與 2026–2030 多分支情境樹（v2.0 方向 C）**：支援歐盟／東協／全球南方 **第三勢力自主指數（`evaluateRegionalBlocs`）**、代理國 **二階供應鏈外溢網路（`networkLinks`）**，以及可一鍵載入對決模式續玩的 **2026–2030 三分支推演樹（基準／科技躍遷／第一島鏈危機）**。

> **English Summary:** A zero-dependency, UI-agnostic multipolar & bipolar geopolitical rivalry engine and playable strategy game-mod SDK featuring six power dimensions (`D1–D6`), dual-track scoring, dual-axis proxy hedging, 2nd-order supply-chain contagion (`networkLinks`), Third-Pole regional bloc autonomy (`EU`, `ASEAN`, `Global South`), 2026–2030 multi-branch scenario trees, walk-forward closed-loop Meta-Calibration (`-9.41%` / `-10.76%` RMSE), AP-budgeted Playable Turn Mode, JSON-Lines stdio RPC bridge, and a unified 2D Equal Earth + 3D Globe web dashboard (`web/index.html`).

---

## 核心特色 · Key Features

- **單一資料來源與統一核心（v1.1 P0）**：
  - `scripts/build_web.mjs` 使用 Node 22 原生型別剝離將 `packages/core/src/*.ts` 轉譯為瀏覽器 ESM（`web/core/*.js`，共 25 個匯出 API），並同步 `scenarios/*.json` 與 `manifest.json`，零第三方相依套件。
- **真實資料管線、季度排程與閉環回測（v1.2–v1.4 方向 A）**：
  - [`evaluateClosedLoopTimeline`](packages/core/src/calibration.ts) 與 [`runBacktestBenchmark`](packages/core/src/calibration.ts)：冷戰（7 錨點）與美日半導體戰（5 錨點）走步前向回測分別降低 RMSE **9.41%** 與 **10.76%**。
  - [`scripts/fetch_open_data.py`](scripts/fetch_open_data.py) ＋ [`.github/workflows/update-anchors.yml`](.github/workflows/update-anchors.yml)：每季自動抓取公開免金鑰 World Bank WDI 指標並發起審查 PR。
- **可玩大戰略模式與跨引擎橋接 SDK（v1.3–v1.5 方向 B）**：
  - [`game_rules.ts`](packages/core/src/game_rules.ts)：7 張平衡策略卡（每回合 3 AP）與 5 種終局判定（壓倒性霸權、體制崩解、全球同盟圍堵、回合優勢、雙極僵持）。
  - [`scripts/engine_bridge.mjs`](scripts/engine_bridge.mjs) ＋ [`examples/python_bridge_demo.py`](examples/python_bridge_demo.py) ＋ [`docs/game_engine_sdk.md`](docs/game_engine_sdk.md)：零相依跨語言 JSON-Lines RPC 協定，供 Python、Unity C# 與 Godot GDScript 直接呼叫。
- **多極板塊、二階傳導與 2026–2030 分支推演樹（v2.0 方向 C）**：
  - [`multipolar.ts`](packages/core/src/multipolar.ts) ＋ [`scripts/run_branches.mjs`](scripts/run_branches.mjs)（`npm run sim:branches`）：同時比較 2026–2030 三條推演路徑的機率期望淨差與相對動量，追蹤 `EU` / `ASEAN` / `GLOBAL_SOUTH` 第三極自主度，並支援在網頁「多極分支」頁籤一鍵「載入續玩」銜接至大戰略對決模式。

---

## 專案架構 · Repository Structure

```text
CompetitionSimulatorGeopoliticworld/
├── packages/core/
│   ├── src/
│   │   ├── types.ts            # 完整 TypeScript 資料型別 (含 v2.0 networkLinks / regionalBlocs / branches)
│   │   ├── engine.ts           # 純邏輯評分引擎 + 二階供應鏈／區域網路傳導
│   │   ├── calibration.ts      # 後設校正、線上閉環校正與 RMSE 回測
│   │   ├── comparison.ts       # 跨時代結構對照與餘弦相似度
│   │   ├── session.ts          # 回合制遊戲模組狀態機 (SimulationSession, 觸發器, undo, save/load)
│   │   ├── bots.ts             # 策略 AI (SwingProxyBot, WeakestDimensionBot, runAutoMatch)
│   │   ├── game_rules.ts       # 行動點戰略卡 (ACTION_CARDS) 與多結局勝利判定 (evaluateGameOutcome)
│   │   ├── multipolar.ts       # 第三勢力板塊自主度與 2026-2030 多分支情境樹引擎
│   │   └── index.ts            # Barrel export
│   └── test/
│       └── engine.test.ts      # Node 22 原生測試套件 (14 項完整測試)
├── schemas/
│   └── scenario.schema.json    # JSON Schema (Draft 2020-12) 劇本驗證規範
├── scenarios/
│   ├── us_cn_2022_2026.json    # 中美博弈 (12 事件 × 37 國 × 8 傳導走廊 × 3 第三極板塊 × 2026-2030 三分支)
│   ├── cold_war_1947_1991.json # 美蘇冷戰 1.0 (16 事件 × 7 基準錨點)
│   ├── us_jp_1980_1995.json    # 美日半導體貿易戰 (8 事件 × 5 基準錨點 + 觸發器)
│   └── game_mod_template.json  # 策略遊戲模組範本 (含 triggers 與 3D visualLayers)
├── examples/
│   └── python_bridge_demo.py   # Python 透過 stdio JSON-Lines 驅動核心引擎範例
├── data/anchors/
│   └── latest_us_cn_anchors.json # 公開硬數據錨點快照 (由季度排程自動更新)
├── scripts/
│   ├── build_web.mjs           # 零依賴編譯 packages/core -> web/core/ 並同步劇本 manifest
│   ├── engine_bridge.mjs       # 跨語言 JSON-Lines Stdio RPC 橋接器 (Unity/Godot/Python)
│   ├── run_branches.mjs        # 2026-2030 多分支推演樹與第三極自主度 CLI
│   ├── validate_scenarios.py   # 驗證所有 scenarios/*.json 規則與參照完整性
│   ├── calibrate_weights.py    # Python 後設校正 CLI
│   ├── run_backtest.mjs        # 閉環校正 RMSE / MAE 回測基準 CLI
│   ├── fetch_open_data.py      # 公開硬數據抓取與正規化 CLI
│   ├── draft_event.py          # 新聞轉標準事件草稿與 LLM 提示詞生成器
│   └── run_bot_match.mjs       # AI vs AI 回合制對戰沙盤 CLI
├── web/
│   ├── index.html              # 統一核心版 2D Equal Earth + 3D 地球儀 + 大戰略對決 + 多極分支樹
│   ├── core/                   # 自動同步自 packages/core/src 的瀏覽器 ESM 模組
│   └── scenarios/              # 自動同步自 scenarios/ 的 JSON 與 manifest.json
├── .github/workflows/
│   ├── ci.yml                  # 自動執行 npm run check
│   ├── pages.yml               # 部署 web/ 至 GitHub Pages
│   └── update-anchors.yml      # 每季自動抓取公開硬數據並發送更新 PR
└── docs/
    ├── game_engine_sdk.md      # 跨引擎串接指南 (TypeScript / Python / Unity / Godot)
    ├── v1_scoring_spec.md
    ├── route_a_scoring_stress_test.md
    └── cold_war_comparison_model.md
```

---

## 快速開始 · Quick Start

環境需求：**Node.js >= 22.6** 與 **Python >= 3.10**（零外部套件依賴，無需 `npm install`）。

```bash
# 1. 一鍵驗證全部流程（前核心同步 + 單元測試 + 劇本驗證 + 後設校正 + 冷戰 RMSE 回測 + 硬數據正規化 + AI 對戰）
npm run check

# 2. 修改 packages/core/src/ 或 scenarios/ 後重新建置瀏覽器包
npm run build:web

# 3. 執行冷戰 1947-1991 走步前向閉環校正回測（RMSE / MAE）
npm run backtest

# 4. 抓取公開硬數據（離線展示 / 即時 World Bank WDI API）
python3 scripts/fetch_open_data.py --offline-demo
python3 scripts/fetch_open_data.py --live --out /tmp/us_cn_anchors.json

# 5. 新聞轉標準事件 JSON（或輸出 LLM 結構化擷取提示詞）
python3 scripts/draft_event.py --print-llm-prompt

# 6. 執行策略遊戲模組 AI 對戰沙盤（含門檻連鎖事件觸發）
npm run sim:bots

# 7. 本機啟動互動戰情面板（支援 Equal Earth 2D / 3D 地球 / 拖曳載入自訂 JSON 劇本）
python3 -m http.server 8080 --directory web
```

---

## 作為遊戲模組使用 · Authoring a Custom Game Mod

```ts
import { readFileSync } from "node:fs";
import {
  SimulationSession,
  SwingProxyBot,
  WeakestDimensionBot,
  runAutoMatch,
} from "./packages/core/src/index.ts";

const mod = JSON.parse(readFileSync("./scenarios/game_mod_template.json", "utf8"));
const session = new SimulationSession(mod, { seed: 2026, daysPerTurn: 30 });

// 玩家或遊戲系統注入決策，自動檢核 triggers 連鎖事件
const turn1 = session.applyAction({
  actor: "A",
  title: "Sol Forward Fleet Patrol",
  dim: "D4",
  targetProxyIso: "MRS",
  dSec: 8,
  dEco: 5,
});
console.log("Fired Triggers:", turn1.firedTriggers);

// 支援存檔／讀檔與撤銷，或直接跑 AI 對戰沙盤
const savedJson = JSON.stringify(session.saveState());
const match = runAutoMatch(mod, SwingProxyBot, WeakestDimensionBot, 5, { seed: 2026 });
console.log("AI Match Winner:", match.winner, "Final Spread:", match.finalSpread.toFixed(2));
```

---

## 授權條款 · License

[MIT License](LICENSE)
