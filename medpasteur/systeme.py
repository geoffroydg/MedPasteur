"""Fonctions propres au système (Windows / Mac) : application au premier plan,
presse-papiers « privé », envoi de touches."""
from __future__ import annotations

import os
import sys
import time

import pyperclip
from pynput.keyboard import Controller, Key

from .parametrage import Raccourci

MAC = sys.platform == "darwin"
WIN = sys.platform == "win32"
_clavier = Controller()

# ---------------------------------------------------------------------------
# Application au premier plan
# ---------------------------------------------------------------------------
if WIN:
    import ctypes
    from ctypes import wintypes

    _u32 = ctypes.WinDLL("user32", use_last_error=True)
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _u32.GetForegroundWindow.restype = wintypes.HWND
    _u32.SetClipboardData.restype = wintypes.HANDLE
    _u32.SetClipboardData.argtypes = (wintypes.UINT, wintypes.HANDLE)
    _k32.GlobalAlloc.restype = wintypes.HGLOBAL
    _k32.GlobalAlloc.argtypes = (wintypes.UINT, ctypes.c_size_t)
    _k32.GlobalLock.restype = ctypes.c_void_p
    _k32.GlobalLock.argtypes = (wintypes.HGLOBAL,)
    _k32.GlobalUnlock.argtypes = (wintypes.HGLOBAL,)
    _u32.OpenClipboard.argtypes = (wintypes.HWND,)

    def app_active():
        h = _u32.GetForegroundWindow()
        pid = wintypes.DWORD()
        _u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        nom = ""
        hp = _k32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if hp:
            buf = ctypes.create_unicode_buffer(1024)
            taille = wintypes.DWORD(1024)
            if _k32.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(taille)):
                nom = buf.value.split("\\")[-1]
            _k32.CloseHandle(hp)
        return h, nom

    def activer(h) -> None:
        if not h:
            return
        fg = _u32.GetWindowThreadProcessId(_u32.GetForegroundWindow(), None)
        moi = _k32.GetCurrentThreadId()
        attache = fg != moi and _u32.AttachThreadInput(moi, fg, True)
        _u32.SetForegroundWindow(h)
        _u32.BringWindowToTop(h)
        if attache:
            _u32.AttachThreadInput(moi, fg, False)

    _FMT_HISTO = _u32.RegisterClipboardFormatW("CanIncludeInClipboardHistory")
    _FMT_CLOUD = _u32.RegisterClipboardFormatW("CanUploadToCloudClipboard")

    def _globale(octets: bytes):
        h = _k32.GlobalAlloc(0x2, len(octets))
        p = _k32.GlobalLock(h)
        ctypes.memmove(p, octets, len(octets))
        _k32.GlobalUnlock(h)
        return h

    def copier(texte: str, html: str | None = None, rtf: str | None = None) -> None:
        """Texte brut seul (html et rtf ignorés), exclu de l'historique
        Windows (Win+V) et du cloud Microsoft."""
        for _ in range(10):
            if _u32.OpenClipboard(None):
                try:
                    _u32.EmptyClipboard()
                    _u32.SetClipboardData(13, _globale((texte + "\0").encode("utf-16-le")))
                    for fmt in (_FMT_HISTO, _FMT_CLOUD):
                        _u32.SetClipboardData(fmt, _globale(b"\0\0\0\0"))
                finally:
                    _u32.CloseClipboard()
                if lire() == texte:
                    return
            time.sleep(0.02)
        pyperclip.copy(texte)

elif MAC:
    import contextlib

    import Quartz
    from AppKit import (NSPasteboard, NSPasteboardTypeHTML, NSPasteboardTypeRTF,
                        NSPasteboardTypeString, NSWorkspace)

    try:
        from ApplicationServices import AXIsProcessTrustedWithOptions, kAXTrustedCheckOptionPrompt
    except ImportError:  # pragma: no cover
        AXIsProcessTrustedWithOptions = None

    def _securiser_pynput() -> None:
        """PIÈGE (Mac) : pynput interroge la disposition du clavier et la touche
        Verr. Maj. depuis son propre fil ; macOS l'interdit hors du fil principal et
        ferme brutalement le logiciel. La disposition est donc lue ici, une fois, et
        les événements « système » (non utilisés) ne sont plus demandés."""
        from pynput.keyboard import Listener, _darwin
        with _darwin.keycode_context() as disposition:
            pass

        @contextlib.contextmanager
        def contexte():
            yield disposition
        _darwin.keycode_context = contexte
        Listener._EVENTS &= ~Quartz.CGEventMaskBit(_darwin.NSSystemDefined)

    try:
        _securiser_pynput()
    except Exception as e:  # autre version de pynput : fonctionnement d'origine
        print("pynput non adapté :", e, file=sys.stderr)

    def lettres_clavier() -> dict:
        """{code de la touche : lettre ou chiffre}, selon la disposition (AZERTY...).
        Avec Option, macOS envoie un autre caractère que la lettre : on lit la touche."""
        try:
            from pynput.keyboard import _darwin
            with _darwin.keycode_context() as disposition:
                table = {vk: _darwin.keycode_to_string(disposition, vk).lower() for vk in range(51)}
        except Exception as e:  # autre version de pynput : fonctionnement d'origine
            print("disposition du clavier illisible :", e, file=sys.stderr)
            return {}
        # AZERTY : la rangée des chiffres donne & é " sans Maj
        chiffres = {18: "1", 19: "2", 20: "3", 21: "4", 23: "5", 22: "6", 26: "7", 28: "8", 25: "9", 29: "0"}
        table = {vk: c for vk, c in table.items() if len(c) == 1 and c.isascii() and c.isalpha()}
        return {**table, **chiffres}

    def evenement_clavier(genre, ev) -> tuple:
        """(code de la touche, True appui / False relâchement / None autre)."""
        appui = {Quartz.kCGEventKeyDown: True, Quartz.kCGEventKeyUp: False}.get(genre)
        return Quartz.CGEventGetIntegerValueField(ev, Quartz.kCGKeyboardEventKeycode), appui

    def passer_devant() -> None:
        """Sans cela, le menu ouvert depuis un autre logiciel peut rester invisible."""
        from AppKit import NSApplication
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)

    def app_active():
        app = NSWorkspace.sharedWorkspace().frontmostApplication()
        if app is None:
            return None, ""
        url = app.executableURL()
        return app, str(url.lastPathComponent() if url else app.localizedName() or "")

    def activer(app) -> None:
        if app is not None:
            app.activateWithOptions_(1 << 1)  # NSApplicationActivateIgnoringOtherApps

    def copier(texte: str, html: str | None = None, rtf: str | None = None) -> None:
        """Texte marqué « confidentiel » : ignoré des gestionnaires d'historique.
        html / rtf : versions mises en forme, en plus du texte brut."""
        pb = NSPasteboard.generalPasteboard()
        pb.prepareForNewContentsWithOptions_(1)  # NSPasteboardContentsCurrentHostOnly : pas d'envoi à l'iPhone/iPad
        # Du plus riche au plus simple : le logiciel prend ce qu'il sait lire
        if rtf:
            pb.setData_forType_(rtf.encode("ascii"), NSPasteboardTypeRTF)
        if html:
            pb.setData_forType_(html.encode("utf-8"), NSPasteboardTypeHTML)
        pb.setString_forType_(texte, NSPasteboardTypeString)
        pb.setString_forType_("", "org.nspasteboard.ConcealedType")
        pb.setString_forType_("", "org.nspasteboard.TransientType")

    def accessibilite_ok(demander: bool = False) -> bool:
        """Sans l'autorisation « Accessibilité », macOS jette les frappes simulées
        sans erreur : rien ne se colle."""
        if AXIsProcessTrustedWithOptions is None:
            return True
        return bool(AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: demander}))

    def _cmd_v() -> None:
        # Touche V physique (code 9, même place en AZERTY et QWERTY) + Commande
        src = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateHIDSystemState)
        for appui in (True, False):
            ev = Quartz.CGEventCreateKeyboardEvent(src, 9, appui)
            Quartz.CGEventSetFlags(ev, Quartz.kCGEventFlagMaskCommand)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)
            time.sleep(0.03)

    def ouvrir_reglages_accessibilite() -> None:
        import subprocess
        subprocess.Popen(["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"])

else:  # Linux (session X11 ; paquets « xclip », « x11-utils », « xdotool »)
    import shutil
    import subprocess

    # PyInstaller impose ses bibliothèques aux programmes lancés (xclip, xprop...) : on rétablit celles du système
    if getattr(sys, "frozen", False):
        origine = os.environ.get("LD_LIBRARY_PATH_ORIG")
        if origine:
            os.environ["LD_LIBRARY_PATH"] = origine
        else:
            os.environ.pop("LD_LIBRARY_PATH", None)

    def _commande(*args) -> str:
        try:
            return subprocess.run(args, capture_output=True, text=True, timeout=2).stdout
        except (OSError, subprocess.SubprocessError):
            return ""

    def app_active():
        """(identifiant de fenêtre, classe) ; ("", "") si « xprop » est absent."""
        ident = _commande("xprop", "-root", "_NET_ACTIVE_WINDOW").split()
        if not ident or not ident[-1].startswith("0x"):
            return None, ""
        classe = _commande("xprop", "-id", ident[-1], "WM_CLASS").split('"')
        return ident[-1], classe[-2] if len(classe) > 2 else ""

    def activer(app) -> None:
        if app and shutil.which("xdotool"):
            _commande("xdotool", "windowactivate", "--sync", app)

    def copier(texte: str, html: str | None = None, rtf: str | None = None) -> None:
        pyperclip.copy(texte)

if not MAC:
    def accessibilite_ok(demander: bool = False) -> bool:
        return True

    def ouvrir_reglages_accessibilite() -> None:
        pass


def autohotkey_actif() -> bool:
    """Vrai si AutoHotkey tourne (il collerait en même temps que le mode secours)."""
    if not WIN:
        return False
    import subprocess
    try:
        liste = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, errors="replace",
                               timeout=5, creationflags=0x08000000).stdout.lower()  # sans fenêtre noire
    except (OSError, subprocess.SubprocessError):
        return False
    return '"autohotkey' in liste or '"drsante.exe"' in liste


def lire() -> str:
    for _ in range(10):
        try:
            return pyperclip.paste() or ""
        except pyperclip.PyperclipException:
            time.sleep(0.03)
    return ""


# ---------------------------------------------------------------------------
# Touches
# ---------------------------------------------------------------------------
_MODIFS = {"ctrl": Key.ctrl, "alt": Key.alt, "shift": Key.shift, "cmd": Key.cmd}
_NOMS = {"tab": Key.tab, "entree": Key.enter, "enter": Key.enter, "echap": Key.esc, "esc": Key.esc,
         "espace": Key.space, "space": Key.space, "haut": Key.up, "up": Key.up, "bas": Key.down,
         "down": Key.down, "gauche": Key.left, "left": Key.left, "droite": Key.right, "right": Key.right,
         "debut": Key.home, "home": Key.home, "fin": Key.end, "end": Key.end, "retour": Key.backspace,
         "backspace": Key.backspace, "suppr": Key.delete, "delete": Key.delete}


def appuyer(r: Raccourci, delai: float = 0.03) -> None:
    t = r.touche
    touche = _NOMS.get(t) or (getattr(Key, t) if t.startswith("f") and len(t) > 1 else t)
    mods = [_MODIFS[m] for m in sorted(r.modificateurs)]
    for m in mods:
        _clavier.press(m)
        time.sleep(delai)
    _clavier.press(touche)
    time.sleep(0.02)
    _clavier.release(touche)
    time.sleep(delai)
    for m in reversed(mods):
        _clavier.release(m)
        time.sleep(delai)


def coller() -> None:
    """Ctrl+V (Windows) ou Cmd+V (Mac)."""
    if MAC:
        _cmd_v()
    else:
        appuyer(Raccourci(frozenset({"ctrl"}), touche="v"))


def attendre_premier_plan(nom: str, delai: float = 1.5) -> bool:
    """Attend que le logiciel `nom` revienne au premier plan (après le menu)."""
    debut = time.time()
    while time.time() - debut < delai:
        if app_active()[1] == nom:
            return True
        time.sleep(0.05)
    return False


def relacher_modificateurs() -> None:
    """Relâche les modificateurs du raccourci encore enfoncés.
    PIÈGE (Windows) : relâcher Alt seul ouvre le menu de l'application ->
    Ctrl est pressé avant et relâché après."""
    base = Key.cmd if MAC else Key.ctrl
    _clavier.press(base)
    for k in (Key.shift, Key.shift_r, Key.alt, Key.alt_r, Key.cmd, Key.ctrl_r, Key.ctrl):
        if k == base:
            continue
        try:
            _clavier.release(k)
        except Exception:
            pass
    _clavier.release(base)

if not MAC:
    def evenement_clavier(genre, ev) -> tuple:  # jamais appelé hors Mac
        return None, None

    def lettres_clavier() -> dict:
        return {}

    def passer_devant() -> None:
        pass
