"""Hear an OpenVoiceOS bus message under both its names, once.

OpenVoiceOS' specifications give the Mycroft-era bus messages new ``ovos.*``
names: ``speak`` is ``ovos.utterance.speak``, ``recognizer_loop:utterance`` is
``ovos.utterance.handle`` and so on (ovos-spec-tools' ``MIGRATION_MAP``).
ovos-bus-client 2.x, on the alpha channel, sends each of them under both names.
Stable and testing send a message only under the name it was sent with.

So, until stable has the bridge:

* **hear both names** - an old core only sends the old one, a new core both;
* **send the old name** - where the bridge is, it adds the ``ovos.*`` one;
* **run once** - when both arrive, the second is a copy and is dropped here,
  whatever bus client is installed.

    from ovos_bus_names import on_both, add_event_both, is_name, legacy, Mirror

    on_both(bus, "speak", handler)               # a bus client
    add_event_both(skill, "speak", handler)      # a skill
    is_name(message.msg_type, "speak")           # True for either name
    legacy("ovos.utterance.speak")               # "speak"

    mirror = Mirror()                            # a raw websocket
    if not mirror.is_copy(msg["type"], msg.get("data"), msg.get("context")):
        ...
"""
import json
import threading
import time

#: Each Mycroft-era name and its ``ovos.*`` name. A copy of ovos-spec-tools'
#: ``MIGRATION_MAP``, so this works where ovos-spec-tools can't be installed;
#: tests/test_names.py keeps the two the same, and js/ovos-bus-names.mjs has
#: the same list.
NAMES = {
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
}

_OTHER = {**NAMES, **{new: old for old, new in NAMES.items()}}

#: The bridge reshapes these messages' data under the other name, so only the
#: context tells their copy.
_RESHAPED = {name for old in ("detach_intent", "mycroft.skill.enable_intent", "mycroft.skill.disable_intent")
             for name in (old, NAMES[old])}

#: Seconds within which the same message under the other name is a copy.
WINDOW = 2.0


def other_name(name):
    """The message's other name, or None when it has only one."""
    return _OTHER.get(name)


def both(name):
    """``name`` and its other name, or just ``name``."""
    other = _OTHER.get(name)
    return (name, other) if other else (name,)


def legacy(name):
    """The Mycroft-era name for either name (any other name as it is)."""
    return name if name in NAMES else _OTHER.get(name, name)


def is_name(msg_type, name):
    """True when ``msg_type`` is ``name`` under either of its names."""
    return legacy(msg_type) == legacy(name)


def _fingerprint(msg_type, data, context):
    data = None if msg_type in _RESHAPED else data
    return json.dumps([data or {}, context or {}], sort_keys=True, default=str)


class Mirror:
    """Tells the copy of a message that arrived under its other name.

    Only a message under the *other* name within ``window`` seconds is a copy:
    the same message twice under one name is two messages.
    """

    def __init__(self, window=WINDOW):
        self.window = window
        self._seen = {}
        self._lock = threading.Lock()

    def is_copy(self, msg_type, data=None, context=None, now=None):
        other = _OTHER.get(msg_type)
        if not other:
            return False
        now = time.monotonic() if now is None else now
        key = _fingerprint(msg_type, data, context)
        with self._lock:
            for seen, at in list(self._seen.items()):
                if now - at > self.window:
                    del self._seen[seen]
            if self._seen.pop((other, key), None) is not None:
                return True
            self._seen[(msg_type, key)] = now
            return False

    def is_copy_of(self, message):
        """``is_copy`` for a Message, a dict or a JSON string."""
        if isinstance(message, str):
            message = json.loads(message)
        if isinstance(message, dict):
            return self.is_copy(message.get("type"), message.get("data"), message.get("context"))
        msg_type = getattr(message, "msg_type", None)     # None (a test's handler(None)): no copy
        return msg_type is not None and self.is_copy(msg_type, message.data, message.context)


def _once(handler, window):
    mirror = Mirror(window)

    def heard(message):
        if not mirror.is_copy_of(message):
            return handler(message)

    heard.__name__ = getattr(handler, "__name__", "heard")
    heard.__doc__ = getattr(handler, "__doc__", None)
    return heard


def on_both(bus, name, handler, window=WINDOW):
    """``bus.on`` under both names, the handler running once per message.

    Returns a function that takes the handler off both names again.
    """
    heard = _once(handler, window)
    for n in both(name):
        bus.on(n, heard)

    def off():
        for n in both(name):
            bus.remove(n, heard)
    return off


def add_event_both(skill, name, handler, window=WINDOW, **kwargs):
    """A skill's ``add_event`` under both names, the handler running once per
    message. ``skill.remove_event(n)`` for each of ``both(name)`` takes it off."""
    heard = _once(handler, window)
    for n in both(name):
        skill.add_event(n, heard, **kwargs)
    return heard
