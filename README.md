# Competition Geopolitics Simulator · 雙極地緣政治競爭模擬架構 (`v1.0`)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Node.js](https://img.shields.io/badge/Node.js-%3E%3D22.6-339933.svg)](package.json)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776ab.svg)](scripts/requirements.txt)

一個**純邏輯與視圖解耦（UI-agnostic）**、可插拔劇本的**雙極大國競爭數據模型與模擬引擎**。

同時面向兩大應用場景：
1. **真實世界地緣政治與歷史對照**：追蹤「中美博弈（2022–2026）」即時事件動態，並內建「美蘇冷戰 1.0（1947–1991）」五大階段歷史基準進行結構對照與回測校準。
2. **策略遊戲模組／模擬器核心（Game Mod Engine）**：只要撰寫一份符合 [JSON Schema](schemas/scenario.schema.json) 的劇本檔（例如內附的科幻範例 [`scenarios/game_mod_template.json`](scenarios/game_mod_template.json)），即可直接掛載六大國力維度、雙軸代理國版圖、時間衰減、非對稱吸收與硬數據後設校正演算法。

> **English Summary:** A UI-agnostic bipolar geopolitical rivalry engine combining six power dimensions (`D1–D6`), dual-track scoring (soft-capped Absolute `0–100` vs. uncapped Relative Momentum `Base = 100`), dual-axis proxy country alignment (`Security` vs. `Economy` with hedging tension detection), posterior hard-data Meta-Calibration, and a standalone 2D Equal Earth + 3D Rotatable Globe interactive dashboard (`web/index.html`). Built for both real-world geopolitical tracking (`US–China`, `US–USSR Cold War`) and pluggable strategy game mods.

---

## 核心特色 · Key Features

- **六大國力維度（`D1–D6`）**：
  - `D1` 前沿科技、太空與生技（AI 算力、晶片、光通訊／量子、理論物理、商業航太、生技醫藥）
  - `D2` 經濟金融與戰略供應鏈（製造／造船／無人機硬體、原料藥、美元／金融結算、海運貿易）
  - `D3` 能源、資源與氣候規則（油氣、核電／特高壓電網、關鍵礦產、碳關稅與綠能標準）
  - `D4` 軍事與戰略威懾（三軍與無人／機械軍團、海空陸戰略投送、軍事太空、網電作戰）
  - `D5` 外交與代理版圖（雙軸安全／經貿對齊光譜、關鍵咽喉航道、第一島鏈與多邊組織）
  - `D6` 內部韌性與社會軟實力（氣候災害防治與復原力、媒體資通訊／短影音對外宣傳與對內認知防禦）
- **通過壓力測試的 `v1.0` 四大核心規則**（詳見 [`docs/route_a_scoring_stress_test.md`](docs/route_a_scoring_stress_test.md) 與 [`docs/v1_scoring_spec.md`](docs/v1_scoring_spec.md)）：
  1. **雙軌解耦與軟上限（Fix 1）**：絕對國力（`0–100`）在 `> 88` 或 `< 12` 啟動阻尼（底限 `0.45`）；相對動量（`Base = 100`）不設上限，真實反映領先者的持續擴張。
  2. **博弈體制標籤（Fix 2）**：事件強制標註 `zero_sum`、`lose_lose`、`win_win`、`unilateral`，防止「雙方皆受損但一方扣較少」被誤判為勝利。
  3. **代理國雙軸光譜與單一管道回饋（Fix 3）**：每個代理國獨立維護安全軸 `a_sec` 與經貿軸 `a_eco`（`[-100, +100]`），偵測對沖張力 `|a_sec - a_eco| >= 55`，並以 `dComp × leverage × 0.65` 單一管道回灌至核心大國，杜絕重複計分。
  4. **硬數據重錨吸收與後設校正（Fix 4）**：定期硬數據節點（`isAnchor: true`）會對前期新聞進行吸收衰減，並透過後設校正迴圈比對新聞預測漂移 $\Delta N_{\text{pred}}$ 與硬數據實際變化 $\Delta B_{\text{obs}}$，自動微調事件類別權重 $w'_{\text{cat}} \in [0.70, 1.30]$。
- **2D 等面積投影 ＋ 3D 可旋轉地球戰情介面（[`web/index.html`](web/index.html)）**：
  - 2D **Equal Earth (2018)** 等面積世界地圖（拒絕麥卡托極區面積誇大）。
  - 3D **可旋轉地球儀**：呈現北極北方海路（NSR）／西北航道（NWP）、南極科考站與低軌／中軌衛星星座（Starlink／Starshield、GPS、ISS vs 千帆／國網、北斗、天宮；以及冷戰史普尼克／阿波羅／和平號演進）。

---

## 專案架構 · Repository Structure

```text
competition-geopolitics-simulator/
├── packages/core/
│   ├── src/
│   │   ├── types.ts            # 完整 TypeScript 資料結構定義 (ScenarioDefinition, PowerSnapshot...)
│   │   ├── engine.ts           # 純邏輯 v1.0 評分引擎 (evaluateScenarioAt, injectEvent...)
│   │   ├── calibration.ts      # 硬數據後設校正演算法 (runMetaCalibration)
│   │   ├── comparison.ts       # 跨時代結構對照與餘弦相似度 (compareScenarios)
│   │   └── index.ts            # Barrel export
│   └── test/
│       └── engine.test.ts      # Node 原生測試套件 (零依賴直接執行)
├── schemas/
│   └── scenario.schema.json    # JSON Schema (Draft 2020-12) 劇本驗證規範
├── scenarios/
│   ├── us_cn_2022_2026.json    # 中美博弈 (12 關鍵事件 × 37 代理國)
│   ├── cold_war_1947_1991.json # 美蘇冷戰 1.0 (5 階段 × 16 里程碑事件 × 37 代理國)
│   └── game_mod_template.json  # 策略遊戲模組範本 (Sol Federation vs Outer Rim Syndicate)
├── scripts/
│   ├── validate_scenarios.py   # 檢查所有 JSON 劇本之 Schema、gamma 加總、時間序與參照完整性
│   ├── calibrate_weights.py    # Python 硬數據後設校正 CLI (--demo / --scenario / --b-obs / --json)
│   ├── fetch_open_data_blueprint.py # 公開硬數據源對照表 (GDELT, UNGA Voeten, SIPRI, McDowell...)
│   └── requirements.txt
├── web/
│   └── index.html              # 單檔獨立版 2D Equal Earth + 3D 地球儀戰情面板 (支援 GitHub Pages)
└── docs/
    ├── v1_scoring_spec.md            # v1.0 正式數學公式與結構規範
    ├── route_a_scoring_stress_test.md # 10 大情境壓力測試與 4 項邊界修正報告
    └── cold_war_comparison_model.md   # 冷戰 1.0 五階段歷史資料來源與對照設計
```

---

## 快速開始 · Quick Start

環境需求：**Node.js >= 22.6**（原生執行 TypeScript，無需 `npm install`）與 **Python >= 3.10**（純標準函式庫，零外部套件依賴）。

```bash
# 1. 一鍵執行全部測試、劇本 Schema 驗證與後設校正展示
npm run check

# 2. 單獨執行 TypeScript 核心引擎單元測試
npm test

# 3. 驗證所有 scenarios/*.json（包含你自訂的遊戲模組劇本）
npm run validate:scenarios

# 4. 執行硬數據後設校正 CLI（可傳入自訂實際觀測值 --b-obs）
python3 scripts/calibrate_weights.py --demo
python3 scripts/calibrate_weights.py --scenario scenarios/us_cn_2022_2026.json --b-obs 85.4 --json

# 5. 檢視公開硬數據來源清單（現代＋冷戰）
python3 scripts/fetch_open_data_blueprint.py --era all
```

### 在 TypeScript / Node.js 專案中引用核心引擎

```ts
import { readFileSync } from "node:fs";
import {
  evaluateScenarioAt,
  injectEvent,
  runMetaCalibration,
  compareScenarios,
} from "./packages/core/src/index.ts";

const usCn = JSON.parse(readFileSync("./scenarios/us_cn_2022_2026.json", "utf8"));
const coldWar = JSON.parse(readFileSync("./scenarios/cold_war_1947_1991.json", "utf8"));

// 評估中美博弈最新狀態
const latest = evaluateScenarioAt(usCn, usCn.events.length - 1);
console.log("US vs CN Composite:", latest.totalAbsA.toFixed(1), latest.totalAbsB.toFixed(1));

// 跨時代比對：當代中美 vs 1983 冷戰星戰計畫階段
const cw1983 = evaluateScenarioAt(coldWar, 12);
const comparison = compareScenarios(latest, usCn, cw1983, coldWar);
console.log("6D Gap Cosine Similarity:", comparison.gapCosineSimilarity.toFixed(3));
```

---

## 作為遊戲模組使用 · Authoring a Custom Game Mod

你可以直接複製 [`scenarios/game_mod_template.json`](scenarios/game_mod_template.json) 建立任何雙極陣營對抗劇本（歷史架空、科幻星際、商戰聯盟等）：

1. 在 `scenarios/` 新增 `<your_mod>.json`，自訂 `sideA` / `sideB` 陣營名稱、代表色與 `baseScores`（`D1–D6`）。
2. 在 `proxies` 定義關鍵中立勢力或戰略節點，設定初始雙軸親向度（`a_sec`, `a_eco`）與六維槓桿矩陣 `lev`。
3. 在 `events` 撰寫事件腳本（確保每筆事件的 `impacts[].gamma` 加總等於 `1.0`），並在回合結算點標記 `"isAnchor": true`。
4. 執行 `npm run validate:scenarios` 驗證資料完整性，並用 `injectEvent(scenario, playerActionEvent)` 在遊戲運行期間即時注入玩家或 AI 的動態決策！

---

## 啟動互動戰情面板 · Web War-Room Demo

[`web/index.html`](web/index.html) 為零建置、單檔獨立版本（內建亮／暗色主題切換、Equal Earth 等面積地圖與 3D 軌道地球儀）：

- **本機開啟**：直接在瀏覽器打開 `web/index.html`，或執行 `python3 -m http.server 8080 --directory web`。
- **GitHub Pages**：在 GitHub Repository `Settings -> Pages` 將來源設為 `main` 分支，即可透過瀏覽器直接展示互動面板。

---

## 授權條款 · License

[MIT License](LICENSE)
