// node --test js/
import { test } from "node:test";
import assert from "node:assert/strict";
import { Mirror, both, isName, legacy, otherName } from "./ovos-bus-names.mjs";

test("names", () => {
  assert.equal(otherName("speak"), "ovos.utterance.speak");
  assert.equal(otherName("ovos.utterance.handled"), null);
  assert.deepEqual(both("ovos.stop"), ["ovos.stop", "mycroft.stop"]);
  assert.deepEqual(both("question:query"), ["question:query"]);
  assert.equal(legacy("ovos.listener.record.started"), "recognizer_loop:record_begin");
  assert.equal(legacy("ovos.utterance.handled"), "ovos.utterance.handled");
  assert.ok(isName("ovos.utterance.speak", "speak"));
  assert.ok(!isName("speak", "mycroft.stop"));
});

test("the copy under the other name is dropped, once", () => {
  const m = new Mirror();
  assert.ok(!m.isCopy("speak", { utterance: "hi", lang: "da" }, { s: 1 }, 0));
  assert.ok(m.isCopy("ovos.utterance.speak", { lang: "da", utterance: "hi" }, { s: 1 }, 0.1));
  assert.ok(!m.isCopy("ovos.utterance.speak", { utterance: "hi", lang: "da" }, { s: 1 }, 0.2));
});

test("the same name twice is two messages", () => {
  const m = new Mirror();
  assert.ok(!m.isCopy("speak", { utterance: "hi" }, {}, 0));
  assert.ok(!m.isCopy("speak", { utterance: "hi" }, {}, 0.1));
});

test("other data, or after the window, is another message", () => {
  const m = new Mirror(2);
  assert.ok(!m.isCopy("speak", { utterance: "hi" }, {}, 0));
  assert.ok(!m.isCopy("ovos.utterance.speak", { utterance: "bye" }, {}, 0.1));
  assert.ok(!m.isCopy("ovos.utterance.speak", { utterance: "hi" }, {}, 5));
});

test("reshaped messages are told by their context", () => {
  const m = new Mirror();
  assert.ok(!m.isCopy("detach_intent", { intent_name: "a.b:c" }, { x: 1 }, 0));
  assert.ok(m.isCopy("ovos.intent.deregister", { skill_id: "a.b", intent_name: "c" }, { x: 1 }, 0.1));
});
