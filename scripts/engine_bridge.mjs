#!/usr/bin/env node
/**
 * JSON-Lines Stdio RPC Bridge for External Game Engines (v1.5 Direction B).
 *
 * Allows Unity (C#), Godot (GDScript), Python, or custom servers to run the
 * exact TypeScript core engine over newline-delimited JSON stdin/stdout.
 *
 * Request format : {"id": 1, "method": "init", "params": {"scenarioPath": "scenarios/game_mod_template.json", "seed": 42}}
 * Response format: {"id": 1, "ok": true, "result": { ... }}
 */

import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { createInterface } from "node:readline";

import {
  ACTION_CARDS,
  SimulationSession,
  SwingProxyBot,
  WeakestDimensionBot,
  buildActionFromCard,
  evaluateRegionalBlocs,
  evaluateScenarioBranches,
} from "../packages/core/src/index.ts";

let session = null;

function requireSession() {
  if (!session) {
    throw new Error("Session not initialized. Call method 'init' or 'load' first.");
  }
  return session;
}

function handleRequest(req) {
  const { method, params = {} } = req;

  switch (method) {
    case "ping":
      return { engine: "CompetitionSimulatorGeopoliticworld", version: "2.0.0" };

    case "list_cards":
      return { cards: ACTION_CARDS };

    case "init": {
      const scenario = params.scenario
        ? params.scenario
        : JSON.parse(readFileSync(resolve(process.cwd(), params.scenarioPath), "utf8"));
      session = new SimulationSession(scenario, {
        seed: params.seed ?? 2026,
        daysPerTurn: params.daysPerTurn ?? 30,
      });
      return {
        scenarioId: scenario.id,
        turn: session.getTurn(),
        snapshot: session.getSnapshot(),
      };
    }

    case "snapshot": {
      const s = requireSession();
      return { turn: s.getTurn(), snapshot: s.getSnapshot() };
    }

    case "play_cards": {
      const s = requireSession();
      const actor = params.actor === "B" ? "B" : "A";
      const aiSide = actor === "A" ? "B" : "A";
      const cards = Array.isArray(params.cards) ? params.cards : [];
      const sc = s.getScenario();
      const snap = s.getSnapshot();
      const nextTurn = s.getTurn() + 1;

      const actions = cards.map((c) =>
        buildActionFromCard(c.cardId, actor, sc, nextTurn, c.targetProxyIso)
      );

      let aiAction = null;
      if (params.aiPolicy === "swing" || params.aiPolicy === "weakest") {
        const bot = params.aiPolicy === "weakest" ? WeakestDimensionBot : SwingProxyBot;
        aiAction = bot.chooseAction({
          actor: aiSide,
          scenario: sc,
          snapshot: snap,
          turn: nextTurn,
          rng: () => s.random(),
        });
        actions.push(aiAction);
      }

      const step = s.stepTurn(actions);
      const outcome = s.evaluateOutcome(params.victoryConfig);
      return { step, aiAction, outcome };
    }

    case "step_turn": {
      const s = requireSession();
      const step = s.stepTurn(Array.isArray(params.actions) ? params.actions : []);
      const outcome = s.evaluateOutcome(params.victoryConfig);
      return { step, outcome };
    }

    case "outcome": {
      const s = requireSession();
      return s.evaluateOutcome(params);
    }

    case "undo": {
      const s = requireSession();
      const undone = s.undo();
      return { undone, turn: s.getTurn(), snapshot: s.getSnapshot() };
    }

    case "save": {
      const s = requireSession();
      return s.saveState();
    }

    case "load": {
      session = SimulationSession.loadState(params.state);
      return { turn: session.getTurn(), snapshot: session.getSnapshot() };
    }

    case "regional_blocs": {
      const s = requireSession();
      return { blocs: evaluateRegionalBlocs(s.getScenario(), s.getSnapshot()) };
    }

    case "branches": {
      const s = requireSession();
      return evaluateScenarioBranches(s.getScenario());
    }

    default:
      throw new Error(`Unknown RPC method: ${method}`);
  }
}

const rl = createInterface({ input: process.stdin, crlfDelay: Infinity });
rl.on("line", (line) => {
  const trimmed = line.trim();
  if (!trimmed) return;
  let id = null;
  try {
    const req = JSON.parse(trimmed);
    id = req.id ?? null;
    const result = handleRequest(req);
    process.stdout.write(JSON.stringify({ id, ok: true, result }) + "\n");
  } catch (err) {
    process.stdout.write(
      JSON.stringify({ id, ok: false, error: err instanceof Error ? err.message : String(err) }) + "\n"
    );
  }
});
