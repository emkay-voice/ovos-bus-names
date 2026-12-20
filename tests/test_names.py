import json
import re
import sys
import types
import urllib.request
from pathlib import Path

import pytest

from ovos_bus_names import (NAMES, Mirror, add_event_both, both, is_name, legacy, on_both,
                            other_name)

ROOT = Path(__file__).resolve().parent.parent
SPEC_TOOLS = "https://raw.githubusercontent.com/OpenVoiceOS/ovos-spec-tools/dev/ovos_spec_tools/messages.py"


class Message:
    def __init__(self, msg_type, data=None, context=None):
        self.msg_type, self.data, self.context = msg_type, data or {}, context or {}


class Bus:
    """A bus as a stable core has it, or with the bridge (both names on the wire)."""

    def __init__(self, bridge):
        self.bridge, self.handlers = bridge, {}

    def on(self, name, handler):
        self.handlers.setdefault(name, []).append(handler)

    def remove(self, name, handler):
        self.handlers.get(name, []).remove(handler)

    def emit(self, message):
        names = both(message.msg_type) if self.bridge else (message.msg_type,)
        for name in names:
            for handler in list(self.handlers.get(name, [])):
                handler(Message(name, dict(message.data), dict(message.context)))


def spec_tools_map():
    try:
        from ovos_spec_tools.messages import MIGRATION_MAP
    except ImportError:
        # ovos-spec-tools isn't on PyPI: read its messages.py from GitHub
        try:
            source = urllib.request.urlopen(SPEC_TOOLS, timeout=20).read().decode()
        except OSError as e:
            pytest.skip(f"ovos-spec-tools can't be read: {e}")
        package = types.ModuleType("ovos_spec_tools")
        package.__path__ = []
        topics = types.ModuleType("ovos_spec_tools.intent_topics")
        topics.intent_topic_counterpart = lambda *a, **k: None
        module = types.ModuleType("ovos_spec_tools.messages")
        sys.modules.update({"ovos_spec_tools": package, "ovos_spec_tools.intent_topics": topics})
        try:
            exec(compile(source, "messages.py", "exec"), module.__dict__)
        finally:
            for name in ("ovos_spec_tools", "ovos_spec_tools.intent_topics"):
                sys.modules.pop(name, None)
        MIGRATION_MAP = module.MIGRATION_MAP
    return {old: getattr(new, "value", new) for old, new in MIGRATION_MAP.items()}


def test_the_names_are_ovos_spec_tools():
    assert NAMES == spec_tools_map()


def test_the_javascript_has_the_same_names():
    js = (ROOT / "js" / "ovos-bus-names.mjs").read_text()
    block = re.search(r"NAMES = Object\.freeze\((\{.*?\})\);", js, re.S).group(1)
    assert json.loads(re.sub(r",\s*}", "}", block)) == NAMES


def test_names():
    assert other_name("speak") == "ovos.utterance.speak"
    assert other_name("ovos.utterance.speak") == "speak"
    assert other_name("ovos.utterance.handled") is None
    assert both("mycroft.stop") == ("mycroft.stop", "ovos.stop")
    assert both("ovos.stop") == ("ovos.stop", "mycroft.stop")
    assert both("question:query") == ("question:query",)
    assert legacy("ovos.listener.record.started") == "recognizer_loop:record_begin"
    assert legacy("speak") == "speak"
    assert legacy("ovos.utterance.handled") == "ovos.utterance.handled"
    assert is_name("ovos.utterance.speak", "speak")
    assert is_name("speak", "ovos.utterance.speak")
    assert not is_name("speak", "mycroft.stop")


def test_the_copy_under_the_other_name_is_dropped():
    mirror = Mirror()
    assert not mirror.is_copy("speak", {"utterance": "hi"}, {"session": 1}, now=0)
    assert mirror.is_copy("ovos.utterance.speak", {"utterance": "hi"}, {"session": 1}, now=0.1)
    # a third one is a message of its own again
    assert not mirror.is_copy("ovos.utterance.speak", {"utterance": "hi"}, {"session": 1}, now=0.2)


def test_the_same_name_twice_is_two_messages():
    mirror = Mirror()
    assert not mirror.is_copy("speak", {"utterance": "hi"}, now=0)
    assert not mirror.is_copy("speak", {"utterance": "hi"}, now=0.1)


def test_other_data_is_another_message():
    mirror = Mirror()
    assert not mirror.is_copy("speak", {"utterance": "hi"}, now=0)
    assert not mirror.is_copy("ovos.utterance.speak", {"utterance": "bye"}, now=0.1)


def test_after_the_window_it_is_a_new_message():
    mirror = Mirror(window=2)
    assert not mirror.is_copy("speak", {"utterance": "hi"}, now=0)
    assert not mirror.is_copy("ovos.utterance.speak", {"utterance": "hi"}, now=5)


def test_names_with_one_name_are_never_copies():
    mirror = Mirror()
    assert not mirror.is_copy("ovos.utterance.handled", {}, now=0)
    assert not mirror.is_copy("ovos.utterance.handled", {}, now=0)


def test_reshaped_messages_are_told_by_their_context():
    mirror = Mirror()
    assert not mirror.is_copy("detach_intent", {"intent_name": "a.b:c"}, {"x": 1}, now=0)
    assert mirror.is_copy("ovos.intent.deregister", {"skill_id": "a.b", "intent_name": "c"}, {"x": 1}, now=0.1)


def test_messages_as_dicts_and_json():
    mirror = Mirror()
    assert not mirror.is_copy_of({"type": "speak", "data": {"utterance": "hi"}, "context": {}})
    assert mirror.is_copy_of('{"type": "ovos.utterance.speak", "data": {"utterance": "hi"}, "context": {}}')
    assert not mirror.is_copy_of(None)


@pytest.mark.parametrize("bridge", [False, True])
@pytest.mark.parametrize("sent", ["speak", "ovos.utterance.speak"])
def test_on_both_runs_once(bridge, sent):
    bus, heard = Bus(bridge), []
    on_both(bus, "speak", lambda m: heard.append(m.data["utterance"]))
    bus.emit(Message(sent, {"utterance": "hi"}))
    bus.emit(Message(sent, {"utterance": "hi"}))
    assert heard == ["hi", "hi"]


def test_on_both_off():
    bus, heard = Bus(True), []
    off = on_both(bus, "mycroft.stop", heard.append)
    off()
    bus.emit(Message("mycroft.stop"))
    assert heard == [] and not any(bus.handlers.values())


def test_add_event_both():
    class Skill:
        def __init__(self):
            self.events = []

        def add_event(self, name, handler, **kwargs):
            self.events.append((name, handler, kwargs))

    def handle_speak(message):
        """What was said."""

    skill = Skill()
    heard = add_event_both(skill, "speak", handle_speak, speak_errors=False)
    assert [e[0] for e in skill.events] == ["speak", "ovos.utterance.speak"]
    assert all(e[1] is heard and e[2] == {"speak_errors": False} for e in skill.events)
    assert heard.__name__ == "handle_speak" and heard.__doc__ == "What was said."
