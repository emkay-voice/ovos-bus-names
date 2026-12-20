// ovos-bus-names for JavaScript: hear an OpenVoiceOS bus message under both
// its names, once. The same as the Python package (ovos_bus_names), for code
// that talks to the bus over a raw websocket and so gets no bridge from
// ovos-bus-client. https://github.com/emkay-voice/ovos-bus-names
//
//   import { Mirror, legacy, isName } from "./ovos-bus-names.mjs";
//   const mirror = new Mirror();
//   ws.onmessage = (e) => {
//     const msg = JSON.parse(e.data);
//     if (mirror.isCopy(msg.type, msg.data, msg.context)) return;   // the copy under the other name
//     switch (legacy(msg.type)) { case "speak": … }                  // either name, as the old one
//   };
//
// Send the old name: where the bridge is, it adds the ovos.* one.

// Each Mycroft-era name and its ovos.* name (ovos-spec-tools' MIGRATION_MAP).
// tests/test_names.py checks that this list is the Python package's.
export const NAMES = Object.freeze({
  "recognizer_loop:utterance": "ovos.utterance.handle",
  "speak": "ovos.utterance.speak",
  "recognizer_loop:audio_output_start": "ovos.audio.output.started",
  "recognizer_loop:audio_output_end": "ovos.audio.output.ended",
  "mycroft.mic.listen": "ovos.mic.listen",
  "speak:b64_audio": "ovos.utterance.speak.b64",
  "speak:b64_audio.response": "ovos.audio.speech",
  "mycroft.audio.queue": "ovos.audio.queue",
  "mycroft.audio.play_sound": "ovos.audio.play_sound",
  "mycroft.audio.speak.status": "ovos.audio.is_speaking",
  "mycroft.audio.speech.stop": "ovos.audio.stop",
  "recognizer_loop:record_begin": "ovos.listener.record.started",
  "recognizer_loop:record_end": "ovos.listener.record.ended",
  "recognizer_loop:sleep": "ovos.listener.sleep",
  "mycroft.awoken": "ovos.listener.awoken",
  "skill.stop.pong": "ovos.stop.pong",
  "mycroft.stop": "ovos.stop",
  "ovos.skills.fallback.register": "ovos.fallback.register",
  "ovos.skills.fallback.deregister": "ovos.fallback.deregister",
  "ovos.skills.fallback.ping": "ovos.fallback.ping",
  "ovos.skills.fallback.pong": "ovos.fallback.pong",
  "complete_intent_failure": "ovos.intent.unmatched",
  "detach_intent": "ovos.intent.deregister",
  "detach_skill": "ovos.skill.deregister",
  "mycroft.skill.enable_intent": "ovos.intent.enable",
  "mycroft.skill.disable_intent": "ovos.intent.disable",
});

const OTHER = new Map();
for (const [old, now] of Object.entries(NAMES)) { OTHER.set(old, now); OTHER.set(now, old); }

// The bridge reshapes these messages' data under the other name, so only the
// context tells their copy.
const RESHAPED = new Set(["detach_intent", "mycroft.skill.enable_intent", "mycroft.skill.disable_intent"]
  .flatMap((old) => [old, NAMES[old]]));

// Seconds within which the same message under the other name is a copy.
export const WINDOW = 2.0;

/** The message's other name, or null when it has only one. */
export const otherName = (name) => OTHER.get(name) ?? null;

/** [name, its other name], or [name]. */
export const both = (name) => (OTHER.has(name) ? [name, OTHER.get(name)] : [name]);

/** The Mycroft-era name for either name (any other name as it is). */
export const legacy = (name) => (name in NAMES ? name : OTHER.get(name) ?? name);

/** True when msgType is name under either of its names. */
export const isName = (msgType, name) => legacy(msgType) === legacy(name);

// JSON with sorted keys, so the same message gives the same text.
function stable(value) {
  if (Array.isArray(value)) return `[${value.map(stable).join(",")}]`;
  if (value && typeof value === "object") {
    return `{${Object.keys(value).sort().map((k) => `${JSON.stringify(k)}:${stable(value[k])}`).join(",")}}`;
  }
  return JSON.stringify(value ?? null);
}

/** Tells the copy of a message that arrived under its other name. Only a
 *  message under the *other* name within `window` seconds is a copy: the same
 *  message twice under one name is two messages. */
export class Mirror {
  constructor(window = WINDOW) {
    this.window = window;
    this.seen = new Map();
  }

  isCopy(msgType, data = null, context = null, now = Date.now() / 1000) {
    const other = OTHER.get(msgType);
    if (!other) return false;
    const key = stable([RESHAPED.has(msgType) ? {} : (data ?? {}), context ?? {}]);
    for (const [seen, at] of this.seen) if (now - at > this.window) this.seen.delete(seen);
    const theirs = `${other}\u0000${key}`;
    if (this.seen.has(theirs)) { this.seen.delete(theirs); return true; }
    this.seen.set(`${msgType}\u0000${key}`, now);
    return false;
  }
}
