# CompetitionSimulatorGeopoliticworld · 雙極地緣政治競爭模擬架構 (`v1.4`)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Node.js](https://img.shields.io/badge/Node.js-%3E%3D22.6-339933.svg)](package.json)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776ab.svg)](scripts/requirements.txt)

一個**純邏輯與視圖解耦（UI-agnostic）**、可插拔劇本的**雙極大國競爭數據模型與模擬引擎**。

同時面向兩大應用場景：
1. **真實世界地緣政治與歷史回測（Route A / v1.4）**：追蹤「中美博弈（2022–2026）」、「美蘇冷戰 1.0（1947–1991）」與「美日半導體貿易戰（1980–1995）」，內建免金鑰公開硬數據排程自動更新、新聞結構化草稿工具，以及**跨錨點線上閉環後設校正（冷戰回測 RMSE `-9.41%`、美日半導體戰回測 RMSE `-10.76%`）**。
2. **策略遊戲模組／回合制模擬器 SDK（Route B）**：內建 [`SimulationSession`](packages/core/src/session.ts) 回合狀態機（支援 `stepTurn`、`applyAction`、`undo`、`saveState/loadState`、Seeded PRNG）、**動態門檻連鎖觸發器（`triggers`）**、紅藍策略 AI（`SwingProxyBot` / `WeakestDimensionBot`），以及可由 JSON 驅動的 **3D 軌道與極地自訂圖層（`visualLayers`）**。

> **English Summary:** A zero-dependency, UI-agnostic bipolar geopolitical rivalry engine & strategy game-mod SDK featuring six power dimensions (`D1–D6`), dual-track scoring, dual-axis proxy hedging, walk-forward closed-loop Meta-Calibration (`-9.41%` RMSE on Cold War, `-10.76%` RMSE on US–Japan Semiconductor Trade War), quarterly open-data automation, stateful `SimulationSession` with dynamic triggers & bot policies, and a unified 2D Equal Earth + 3D Globe web dashboard (`web/index.html`) deployed via GitHub Pages.

---

## 核心特色 · Key Features

- **單一資料來源與統一核心（v1.1 P0）**：
  - `scripts/build_web.mjs` 使用 Node 22 原生型別剝離將 `packages/core/src/*.ts` 轉譯為瀏覽器 ESM（`web/core/*.js`），並同步 `scenarios/*.json` 與 `manifest.json`，零第三方相依套件。
  - 網頁面板 [`web/index.html`](web/index.html) 直接載入統一引擎與劇本清單，支援**拖曳／上傳自訂 JSON 劇本**、**一鍵匯出模擬快照**、**閉環回測 RMSE 視覺化曲線**與**動態觸發器監控面板**，並附帶 [`.github/workflows/pages.yml`](.github/workflows/pages.yml) 自動部署至 GitHub Pages。
- **六大國力維度（`D1–D6`）與四大壓力測試規則**：
  - `D1` 前沿科技／太空／生技、`D2` 經濟金融與戰略供應鏈、`D3` 能源／資源／氣候規則、`D4` 軍事與戰略威懾、`D5` 外交與代理版圖、`D6` 內部韌性與社會軟實力（詳見 [`docs/v1_scoring_spec.md`](docs/v1_scoring_spec.md)）。
- **真實資料管線、季度排程與閉環回測（v1.2–v1.4 方向 A）**：
  - [`evaluateClosedLoopTimeline`](packages/core/src/calibration.ts) 與 [`runBacktestBenchmark`](packages/core/src/calibration.ts)：在冷戰（7 錨點）與美日半導體戰（5 錨點）上執行無洩漏走步前向回測，分別降低預測 RMSE **9.41%** 與 **10.76%**。
  - [`scripts/fetch_open_data.py`](scripts/fetch_open_data.py) ＋ [`.github/workflows/update-anchors.yml`](.github/workflows/update-anchors.yml)：每季自動抓取公開免金鑰 World Bank WDI 指標更新 `data/anchors/latest_us_cn_anchors.json` 並自動建立審查 PR。
  - [`scripts/draft_event.py`](scripts/draft_event.py)：將新聞轉換為符合 Schema 的事件 JSON（自動正規化 `gamma` 總和為 `1.0`），並內建 `--print-llm-prompt` 輸出反偏誤三視角擷取提示詞。
- **策略遊戲模組 SDK 與 3D 劇本化圖層（v1.3 路線 B）**：
  - [`SimulationSession`](packages/core/src/session.ts) ＋ [`bots.ts`](packages/core/src/bots.ts)：支援回合推進、條件門檻連鎖事件、撤銷、存檔／讀檔與決定性 AI 對戰沙盤（網頁版提供「AI 推演一回合」按鈕）。
  - 劇本 JSON 可選配 `visualLayers`（`polarSites`、`orbitalLayers`），如 [`scenarios/game_mod_template.json`](scenarios/game_mod_template.json) 即會於 3D 地球儀動態渲染自訂星際軌道要塞與極地基地。

---

## 專案架構 · Repository Structure

```text
CompetitionSimulatorGeopoliticworld/
├── packages/core/
│   ├── src/
│   │   ├── types.ts            # 完整 TypeScript 資料型別 (Scenario, GroundTruthAnchor, Trigger, VisualLayers...)
│   │   ├── engine.ts           # 純邏輯 v1.0 評分引擎 (evaluateScenarioAt, injectEvent...)
│   │   ├── calibration.ts      # 後設校正、線上閉環校正與 RMSE 回測 (runMetaCalibration, runBacktestBenchmark)
│   │   ├── comparison.ts       # 跨時代結構對照與餘弦相似度 (compareScenarios)
│   │   ├── session.ts          # 回合制遊戲模組狀態機 (SimulationSession, 觸發器, undo, save/load)
│   │   ├── bots.ts             # 策略 AI 介面與自動對戰 (SwingProxyBot, WeakestDimensionBot, runAutoMatch)
│   │   └── index.ts            # Barrel export
│   └── test/
│       └── engine.test.ts      # Node 22 原生測試套件 (11 項完整單元與整合測試)
├── schemas/
│   └── scenario.schema.json    # JSON Schema (Draft 2020-12) 劇本驗證規範
├── scenarios/
│   ├── us_cn_2022_2026.json    # 中美博弈 (12 關鍵事件 × 37 代理國)
│   ├── cold_war_1947_1991.json # 美蘇冷戰 1.0 (5 階段 × 16 事件 × 7 歷史硬數據基準錨點)
│   ├── us_jp_1980_1995.json    # 美日半導體貿易戰 (5 階段 × 8 事件 × 16 節點 × 5 基準錨點 + 觸發器)
│   └── game_mod_template.json  # 策略遊戲模組範本 (含動態觸發器 triggers 與 3D visualLayers)
├── data/anchors/
│   └── latest_us_cn_anchors.json # 公開硬數據錨點快照 (由季度排程自動更新)
├── scripts/
│   ├── build_web.mjs           # 零依賴編譯 packages/core -> web/core/ 並同步劇本 manifest
│   ├── validate_scenarios.py   # 驗證所有 scenarios/*.json 規則與參照完整性
│   ├── calibrate_weights.py    # Python 後設校正 CLI
│   ├── run_backtest.mjs        # 閉環校正 RMSE / MAE 回測基準 CLI (冷戰 & 美日半導體)
│   ├── fetch_open_data.py      # 公開硬數據抓取與正規化 CLI (--live / --offline-demo)
│   ├── draft_event.py          # 新聞轉標準事件草稿與 LLM 提示詞生成器
│   ├── run_bot_match.mjs       # AI vs AI 回合制對戰沙盤 CLI
│   └── fetch_open_data_blueprint.py
├── web/
│   ├── index.html              # 統一核心版 2D Equal Earth + 3D 地球儀戰情面板 (含回測曲線／觸發器監控／AI 回合)
│   ├── core/                   # 自動同步自 packages/core/src 的瀏覽器 ESM 模組
│   └── scenarios/              # 自動同步自 scenarios/ 的 JSON 與 manifest.json
├── .github/workflows/
│   ├── ci.yml                  # 自動執行 npm run check
│   ├── pages.yml               # 合併至 main 時自動啟用並部署 web/ 至 GitHub Pages
│   └── update-anchors.yml      # 每季自動抓取公開硬數據並發送更新 PR
└── docs/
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
