"""Alerte « nouvelle version disponible ».

Chaque fabrication sur « main » reçoit un numéro (donnees/build.txt, écrit par
GitHub) ; le même numéro est publié dans version.txt, à côté des fichiers à
télécharger, une fois qu'ils y sont tous. Rien n'est envoyé ni installé seul.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

from . import __version__
from .maj_prompt import telecharger
from .parametrage import dossier_donnees

# Adresses figées dans le code (non modifiables par les réglages)
BASE = "https://github.com/geoffroydg/MedPasteur/releases/download/derniere/"
URL_VERSION = BASE + "version.txt"


def version_locale(donnees: Path | None = None) -> str | None:
    """« 0.5.0.12 » ; None hors logiciel fabriqué (développement) : rien à comparer."""
    try:
        numero = ((donnees or dossier_donnees()) / "build.txt").read_text(encoding="utf-8-sig").strip()
    except OSError:
        return None
    return f"{__version__}.{numero}" if numero.isdigit() else None


def _nombres(version: str) -> tuple[int, ...] | None:
    v = (version or "").strip()
    return tuple(map(int, v.split("."))) if re.fullmatch(r"\d+(\.\d+){1,3}", v) else None


def chercher(locale: str | None, lire: Callable[[str], str] = telecharger) -> str | None:
    """La version publiée si elle est plus récente, sinon None (aussi sans internet)."""
    if not locale:
        return None
    try:
        publiee = lire(URL_VERSION).strip()
    except (OSError, ValueError):
        return None
    a, b = _nombres(publiee), _nombres(locale)
    return publiee if a and b and a > b else None


def fichier(windows: bool, mac: bool, portable: bool) -> str:
    if windows:
        return "MedPasteur-Portable-Windows.zip" if portable else "MedPasteur-Installation.exe"
    if mac:
        return "MedPasteur-Portable-Mac.zip" if portable else "MedPasteur-Mac.dmg"
    return "MedPasteur-Portable-Linux.tar.gz" if portable else "MedPasteur-Linux.tar.gz"


def consignes(windows: bool, mac: bool, portable: bool) -> str:
    if portable:
        quoi = "Décompressez-le, puis remplacez MedPasteur sur la clé par le nouveau.\n" \
               "Ne touchez pas à « portable.txt » ni au dossier « reglages »."
    elif windows:
        quoi = "Double-cliquez sur le fichier téléchargé. Vos réglages sont conservés."
    elif mac:
        quoi = "Ouvrez le fichier, glissez MedPasteur dans Applications et choisissez « Remplacer ».\n" \
               "Redonnez ensuite l'autorisation Accessibilité (retirer MedPasteur, puis l'ajouter)."
    else:
        quoi = "Décompressez-le et remplacez l'ancien MedPasteur."
    return "1. Téléchargez le fichier.\n2. Quittez MedPasteur.\n3. " + quoi
