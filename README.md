# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-bus-names/main/icon.png' card_color='#A23B72' width='50' height='50' style='vertical-align:bottom'/> ovos-bus-names

> **Alpha** – it works, but how it is used may still change.

Hear an OpenVoiceOS bus message under both its names – the Mycroft-era one and
the new `ovos.*` one – and run once, on every release channel. Made for
[Emkay](https://emkay.ai), works on any OpenVoiceOS.

```
pip install ovos-bus-names
```

## Why

OpenVoiceOS' specifications give the old bus messages new names. *"What time
is it?"* used to arrive as `recognizer_loop:utterance` and be answered with
`speak`. Now they are `ovos.utterance.handle` and `ovos.utterance.speak`.

Not every OpenVoiceOS has got there yet:

| Release channel | ovos-bus-client | A message is sent as |
|---|---|---|
| stable, testing | 1.x | the name it was sent with, only |
| alpha | 2.x | **both** names – the bus adds the other one |

So a skill or plugin that wants to work everywhere today:

1. **hears both names** – a stable core only sends the old one, an alpha core both;
2. **sends the old name** – where the bus has the bridge, it adds the `ovos.*` one;
3. **runs once** – when both arrive, the second is a copy.

This package does 1 and 3, so a repo doesn't have to write it again. Once
stable has the bridge, the rule turns round and the `ovos.*` names are all
that is needed – then this package is no longer needed either.

## How to use it

In a skill:

```python
from ovos_bus_names import add_event_both

add_event_both(self, "speak", self.handle_speak)        # speak and ovos.utterance.speak
```

With a bus client:

```python
from ovos_bus_names import on_both

off = on_both(bus, "recognizer_loop:record_begin", on_listening)
...
off()                                                   # off both names again
```

When the message type is checked:

```python
from ovos_bus_names import is_name, legacy

if is_name(message.msg_type, "speak"):                  # either name
    ...
match legacy(msg_type):                                 # either name, as the old one
    case "speak": ...
```

Over a raw websocket (Home Assistant, a web page), where there is no
ovos-bus-client and so no bridge either – keep one `Mirror` for the connection:

```python
from ovos_bus_names import Mirror

mirror = Mirror()
msg = json.loads(frame)
if mirror.is_copy(msg["type"], msg.get("data"), msg.get("context")):
    return                                              # the copy under the other name
```

The same in JavaScript, in [`js/ovos-bus-names.mjs`](https://github.com/emkay-voice/ovos-bus-names/blob/main/js/ovos-bus-names.mjs)
(`Mirror`, `isCopy`, `legacy`, `isName`, `both`, `otherName`).

## How it tells a copy

A message is a copy when the same data and context arrived under its *other*
name less than 2 seconds before. The same message twice under one name is
two messages, and runs twice. For the three messages whose data the bridge
reshapes (`detach_intent`, `mycroft.skill.enable_intent`,
`mycroft.skill.disable_intent`) only the context is compared.

ovos-bus-client 2.x drops copies too. Here it is done again because a skill's
`add_event` wraps the handler once per name, which hides from the bus client
that the two are one handler – and because stable and raw websockets have no
bridge at all.

## The names

The list is a copy of [ovos-spec-tools](https://github.com/OpenVoiceOS/ovos-spec-tools)'
`MIGRATION_MAP`, so it works where ovos-spec-tools can't be installed. The
tests check that the copy, ovos-spec-tools and the JavaScript list are the same.
[OVOS Atlas](https://emkay.ai/atlas/) shows which repos still use the old names.

## Category
**Developer tools**

## Tags
#messagebus #migration #developers

## Questions and ideas

Ask, share an idea or show what you made in [Emkay's discussions](https://github.com/orgs/emkay-voice/discussions) – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-bus-names/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.
