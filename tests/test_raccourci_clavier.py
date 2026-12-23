import os

import pytest

pytest.importorskip("tkinter")
pytest.importorskip("pynput")
if os.name != "nt" and not os.environ.get("DISPLAY"):
    pytest.skip("pynput a besoin d'un écran", allow_module_level=True)

from pynput import keyboard  # noqa: E402

from medpasteur import appli, systeme  # noqa: E402


def test_option_et_touche_retenue(monkeypatch):
    # « événement » factice : (code, appui)
    monkeypatch.setattr(systeme, "evenement_clavier", lambda genre, ev: ev)
    recus = []
    r = appli.RaccourcisClavier({"<ctrl>+<alt>+h": lambda: recus.append(1)}, {4: "h"})
    for k in (keyboard.Key.ctrl_l, keyboard.Key.alt_l):
        r._on_press(k, False)
    assert r._intercepter(None, (0, None)) == (0, None)
    r._on_press(keyboard.KeyCode(vk=4, char="Ì"), False)
    assert recus == [1]
    assert r._intercepter(None, (4, True)) is None and r._intercepter(None, (4, True)) is None
    assert r._intercepter(None, (4, False)) is None
    assert r._intercepter(None, (4, True)) == (4, True)  # H seul ensuite : laissé au logiciel
