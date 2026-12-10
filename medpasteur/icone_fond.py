"""Icône permanente : zone de notification (Windows, près de l'horloge) ou
barre des menus (Mac). MedPasteur reste ainsi en tâche de fond quand sa
fenêtre est fermée. Les clics sont transmis à la fenêtre par une file."""
from __future__ import annotations

import queue
import sys
from pathlib import Path


def installer(file: queue.Queue, images: Path):
    """Installe l'icône ; renvoie un objet à garder (ou None si impossible)."""
    try:
        if sys.platform == "win32":
            return _windows(file, images)
        if sys.platform == "darwin":
            return _mac(file, images)
    except Exception as e:  # l'outil reste utilisable sans icône
        print("Icône indisponible :", e, file=sys.stderr)
    return None


def _windows(file, images):
    import pystray
    from PIL import Image

    def act(nom):
        return lambda icone, item: file.put((nom, None))

    menu = pystray.Menu(
        pystray.MenuItem("Ouvrir MedPasteur", act("montrer"), default=True),
        pystray.MenuItem("Copier le prompt Heidi", act("prompt")),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quitter MedPasteur", act("quitter")),
    )
    icone = pystray.Icon("MedPasteur", Image.open(images / "barre_win.png"), "MedPasteur", menu)
    icone.run_detached()
    return icone


def _mac(file, images):
    from AppKit import NSImage, NSMenu, NSMenuItem, NSStatusBar, NSVariableStatusItemLength
    from Foundation import NSObject

    class Cible(NSObject):
        def ouvrir_(self, _):
            file.put(("montrer", None))

        def prompt_(self, _):
            file.put(("prompt", None))

        def quitter_(self, _):
            file.put(("quitter", None))

    cible = Cible.alloc().init()
    item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
    image = NSImage.alloc().initWithContentsOfFile_(str(images / "barre_mac.png"))
    if image is not None:
        image.setSize_((18, 18))
        image.setTemplate_(True)  # s'adapte au mode clair / sombre
        item.button().setImage_(image)
    else:
        item.button().setTitle_("MP")
    item.button().setToolTip_("MedPasteur")
    menu = NSMenu.alloc().init()
    for titre, action in (("Ouvrir MedPasteur", "ouvrir:"), ("Copier le prompt Heidi", "prompt:"),
                          (None, None), ("Quitter MedPasteur", "quitter:")):
        if titre is None:
            menu.addItem_(NSMenuItem.separatorItem())
            continue
        mi = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(titre, action, "")
        mi.setTarget_(cible)
        menu.addItem_(mi)
    item.setMenu_(menu)
    return (item, cible, menu)
