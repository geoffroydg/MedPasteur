"""« Lancer au démarrage de l'ordinateur », sans droits administrateur.

Windows : clé « Run » de l'utilisateur (HKCU).
Mac     : LaunchAgent dans ~/Library/LaunchAgents.
Indisponible en version portable (l'ordinateur d'un confrère reste intact).
"""
from __future__ import annotations

import os
import plistlib
import sys
from pathlib import Path

from .parametrage import est_portable

NOM = "MedPasteur"
LABEL = "fr.medpasteur.app"
ARGUMENT = "--cache"  # lancé avec l'ordinateur : icône seule, sans fenêtre
CLE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


def disponible() -> bool:
    return bool(getattr(sys, "frozen", False)) and sys.platform in ("win32", "darwin") and not est_portable()


def commande_windows(executable: str) -> str:
    return f'"{executable}" {ARGUMENT}'


def arguments_mac(executable: str) -> list[str]:
    """Ouvre l'application comme un double-clic (autorisations macOS conservées)."""
    for parent in Path(executable).parents:
        if parent.suffix.lower() == ".app":
            return ["/usr/bin/open", "-g", str(parent), "--args", ARGUMENT]
    return [executable, ARGUMENT]


def contenu_plist(executable: str) -> bytes:
    return plistlib.dumps({"Label": LABEL, "ProgramArguments": arguments_mac(executable),
                           "RunAtLoad": True, "LimitLoadToSessionType": "Aqua"})


def emplacement_provisoire(executable: str) -> bool:
    """Mac : application lancée depuis l'image disque ou une copie temporaire."""
    return executable.startswith("/Volumes/") or copie_temporaire(executable)


def copie_temporaire(executable: str) -> bool:
    """Mac : copie de sécurité « App Translocation » ; portable.txt n'y est pas visible."""
    return "/AppTranslocation/" in executable


def chemin_plist() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def actif() -> bool:
    """Vrai seulement si le démarrage vise le logiciel actuel (pas un ancien emplacement)."""
    if not disponible():
        return False
    try:
        if sys.platform == "win32":
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLE_RUN) as cle:
                valeur = winreg.QueryValueEx(cle, NOM)[0]
            return os.path.normcase(str(valeur)) == os.path.normcase(commande_windows(sys.executable))
        p = plistlib.loads(chemin_plist().read_bytes())
        return p.get("ProgramArguments") == arguments_mac(sys.executable)
    except Exception:  # absent ou illisible (plistlib lève plusieurs types d'erreurs)
        return False


def regler(activer: bool) -> None:
    """Active ou désactive le lancement au démarrage ; OSError en cas d'échec."""
    if not disponible():
        raise OSError("Lancement au démarrage indisponible pour cette version de MedPasteur.")
    if sys.platform == "win32":
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, CLE_RUN, 0, winreg.KEY_SET_VALUE) as cle:
            if activer:
                winreg.SetValueEx(cle, NOM, 0, winreg.REG_SZ, commande_windows(sys.executable))
            else:
                try:
                    winreg.DeleteValue(cle, NOM)
                except FileNotFoundError:
                    pass
        return
    chemin = chemin_plist()
    if not activer:
        chemin.unlink(missing_ok=True)
        return
    if emplacement_provisoire(sys.executable):
        raise OSError("Glissez d'abord MedPasteur dans le dossier Applications, puis relancez-le.")
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(contenu_plist(sys.executable))
