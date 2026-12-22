"""Mise à jour automatique du prompt Heidi.

Deux sources, sur la branche « main » (version validée) :
- le prompt de Dr Santé outils ;
- les règles d'adaptation du dépôt MedPasteur (accessibles seulement si ce dépôt
  est public ; sinon celles livrées avec le logiciel sont utilisées).
Seuls ces deux fichiers sont téléchargés ; rien n'est envoyé.
"""
from __future__ import annotations

import hashlib
import json
import os
import ssl
import urllib.request
from pathlib import Path
from typing import Callable

from . import adaptation
from .parametrage import dossier_donnees, dossier_reglages

# Adresses figées dans le code (non modifiables par les réglages)
URL_PROMPT = "https://raw.githubusercontent.com/geoffroydg/drsante-outils/main/prompts/heidi_consultation.txt"
URL_ADAPTATION = "https://raw.githubusercontent.com/geoffroydg/MedPasteur/main/medpasteur/donnees/adaptation.json"

CACHE = "prompt_synchronise.txt"


def telecharger(url: str) -> str:
    contexte = ssl.create_default_context()  # certificats du système
    try:
        import certifi
        contexte.load_verify_locations(certifi.where())  # secours (Mac)
    except ImportError:
        pass
    with urllib.request.urlopen(url, timeout=15, context=contexte) as r:
        return r.read(1_000_000).decode("utf-8-sig")


def _adaptations(lire: Callable[[str], str]):
    """Règles en ligne d'abord, puis celles livrées."""
    try:
        yield json.loads(lire(URL_ADAPTATION))
    except (OSError, ValueError):
        pass
    yield json.loads((dossier_donnees() / "adaptation.json").read_text(encoding="utf-8-sig"))


def synchroniser(balises: list[str], lire: Callable[[str], str] = telecharger,
                 dossier: Path | None = None) -> str:
    """Télécharge, adapte, vérifie et enregistre le prompt ; le renvoie.
    En cas d'échec (OSError, ValueError), le prompt précédent est conservé."""
    source = lire(URL_PROMPT)
    erreur = None
    for regles in _adaptations(lire):
        try:
            prompt = adaptation.adapter(source, regles)
            adaptation.verifier(prompt, balises)
            break
        except adaptation.ErreurAdaptation as e:
            erreur = e
    else:
        raise erreur
    d = dossier or dossier_reglages()
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / (CACHE + ".tmp")
    tmp.write_text(prompt, encoding="utf-8")
    os.replace(tmp, d / CACHE)
    return prompt


def empreinte(texte: str) -> str:
    return hashlib.sha256(texte.strip().encode("utf-8")).hexdigest()
