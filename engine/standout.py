# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.

import json
from pathlib import Path
import sys
import zlib

from money import joaat
import garagelooks
import garagevariants
from standoutdata import RECIPES

ART = Path(getattr(sys, '_MEIPASS', None) or Path(__file__).resolve().parents[1]) / 'ui' / 'art' / 'standouts'
PLATES = {}
TRACKER_PARTS = frozenset({0x3a402c7e, 0x499debec, 0x6cfddd3e, 0xbcd8a25f})
TRACKER_ITEMS = frozenset({0x24532939, 0x2650b00f})
CONFIG_LOOKS = {**garagelooks.LOOKS, **garagevariants.LOOKS}
GAME = garagevariants.STANDOUTS
CALLED = garagevariants.CALLED
MISSION = garagevariants.MISSION
ALL = {**RECIPES, **CONFIG_LOOKS, **GAME, **CALLED, **MISSION}
BY_PRESET = {preset: (model, preset) for model, preset in ALL}
RECIPE_NOTES = {
    (0xba5334ac, 0x842a9a8f): (
        'In the game this Toros gets its gold body and scorched rear from its mission, and the game does not put that '
        'look on a car you own, so an added one keeps the plain dark paint of the base model. For a gold Toros you can '
        'keep, add the Lustrous Toros instead.'),
}


def recipe(model, preset):
    k = (model, preset)
    return RECIPES.get(k) or CONFIG_LOOKS.get(k) or GAME.get(k) or CALLED.get(k) or MISSION.get(k)


def offered():
    return [*RECIPES.items(), *CONFIG_LOOKS.items(), *GAME.items(), *CALLED.items(), *MISSION.items()]


def config(model, preset):
    c = garagelooks.CONFIG.get((model, preset))
    return c if c is not None else garagevariants.CONFIG.get((model, preset))


def kind(model, preset):
    k = (model, preset)
    return ('standout' if k in RECIPES else 'look' if k in CONFIG_LOOKS else 'called' if k in CALLED
            else 'mission' if k in MISSION else 'game')


def called(model, preset):
    return (model, preset) in CALLED


def mission(model, preset):
    k = (model, preset)
    return (garagevariants.MODEL3D[k], garagevariants.DROPPED[k]) if k in MISSION else None


def note(model, preset):
    return garagevariants.NOTE.get((model, preset)) or RECIPE_NOTES.get((model, preset))


def tracker_slot(model):
    return joaat(f'slotid_vmod_{model}_base_tracker')


def checksum(model, preset, recipe):
    values = (model, preset, recipe['spec'], recipe['item'], recipe['saved_preset'], recipe['parts'], recipe['children'])
    return zlib.crc32(json.dumps(values, separators=(',', ':')).encode('ascii'))


def picture(model, preset):
    name = '%08x-%08x.webp' % (model, preset)
    return name if (ART / name).is_file() else None
