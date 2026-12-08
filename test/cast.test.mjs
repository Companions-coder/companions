import assert from "node:assert/strict";
import { test } from "node:test";
import { Cast } from "../app/cast.mjs";
import { ActivityObserver } from "../app/activity.mjs";
import bridge from "../hooks/bridge.cjs";

const models = ["classic", "miles", "gwen", "noir", "2099"];
const defaults = { model: "classic", workerModels: models, limit: 3 };
const run = (key, options) => ({ key, busy: true, ...options });

test("the cast honors the limit and the chosen worker variants", () => {
  const cast = new Cast();
  const work = [run("parent"), run("first", { parent: "parent" }), run("second"), run("third")];
  const lineup = cast.lineup(work, { ...defaults, workerModels: ["classic", "gwen", "2099"] });
  assert.deepEqual(lineup.map(entry => [entry.session.key, entry.model]), [
    ["parent", "classic"], ["first", "gwen"], ["second", "2099"],
  ]);
  assert.deepEqual(cast.lineup(work, { ...defaults, workerModels: [] }).map(entry => entry.model), ["classic"]);
});

test("a hidden run can use the main character even when the limit is one", () => {
  const cast = new Cast();
  const parent = run("parent");
  const worker = run("worker", { parent: "parent" });
  const preferences = { ...defaults, workerModels: [], limit: 1 };
  assert.equal(cast.lineup([parent, worker], preferences)[0].session.key, "parent");
  cast.select("worker");
  assert.equal(cast.lineup([parent, worker], preferences)[0].session.key, "worker");
  assert.equal(cast.lineup([parent, { ...worker, busy: false, recent: true }], preferences)[0].session.key, "worker");
  assert.equal(cast.lineup([parent], preferences)[0].session.key, "parent");
  assert.equal(cast.selected, undefined);
});

test("a run that disconnects before the first frame uses the main character", () => {
  const cast = new Cast();
  const disconnected = run("main", { busy: false, recent: true, phase: "disconnected" });
  const [{ session }] = cast.lineup([disconnected], { ...defaults, limit: 1 });
  assert.equal(session, disconnected);
});

test("variants stay distinct when a hidden worker returns to the cast", () => {
  const cast = new Cast();
  const parent = run("parent");
  const a = run("a");
  const b = run("b");
  const parked = { ...a, busy: false };
  assert.deepEqual(cast.lineup([parent, a], defaults).map(entry => entry.model), ["classic", "miles"]);
  assert.deepEqual(cast.lineup([parent, parked, b], defaults).map(entry => entry.model), ["classic", "miles"]);
  assert.deepEqual(cast.lineup([parent, a, b], defaults).map(entry => entry.model), ["classic", "miles", "gwen"]);
});

test("the tray can distinguish runs and workers without a prompt or a title", () => {
  const observer = new ActivityObserver("");
  observer.receive(bridge.envelope("opencode", "turn-start", "first"));
  observer.receive(bridge.envelope("opencode", "worker-start", "first", { worker: "worker" }));
  observer.receive(bridge.envelope("claude", "turn-start", "another"));
  const [first, worker, another] = observer.snapshot();
  assert.deepEqual([first.number, worker.number, another.number], [1, 2, 1]);
  assert.equal(worker.parent, first.key);
});
