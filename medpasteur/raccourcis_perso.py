"""Raccourcis personnels, valables dans tous les logiciels.

Écriture proche d'AutoHotkey, en un seul texte :
  Bien cordialement,{Entree}
  {OBSERVATION}{Tab 2}{KINE}
{Tab}, {Entree}, {Ctrl+A} : touches ; {Pause 500} : attente en millisecondes ;
{OBSERVATION}, {COURRIER}... : partie de la synthèse Heidi copiée.
Toute autre accolade ({NomPatient}, {MEDECIN}) reste du texte.
Code pur : testé par tests/test_raccourcis_perso.py.
"""
from __future__ import annotations

import re

from .parametrage import analyser_touche

__all__ = ["vers_etapes", "vers_texte", "resoudre"]

_JETON = re.compile(r"\{([^{}\r\n]+)\}")
_NOMS = {"entrée": "Entree", "entree": "Entree", "enter": "Entree", "tab": "Tab", "echap": "Echap",
         "échap": "Echap", "esc": "Echap"}


def vers_etapes(texte: str, balises: list[str]) -> list[dict]:
    etapes: list[dict] = []
    tampon: list[str] = []

    def vider():
        if "".join(tampon):
            etapes.append({"coller": "".join(tampon)})
        tampon.clear()

    fin = 0
    for m in _JETON.finditer(texte or ""):
        tampon.append(texte[fin:m.start()])
        fin = m.end()
        etape = _jeton(m[1].strip(), balises)
        if etape is None:
            tampon.append(m[0])
        else:
            vider()
            etapes.append(etape)
    tampon.append((texte or "")[fin:])
    vider()
    return etapes


def _jeton(t: str, balises: list[str]) -> dict | None:
    if t in balises:
        return {"coller": "$" + t}
    nom, _, nombre = t.partition(" ")
    if nombre and not nombre.strip().isdigit():
        return None
    fois = int(nombre) if nombre else 1
    if nom.lower() == "pause" and nombre:
        return {"pause": min(fois, 10000)}
    nom = _NOMS.get(nom.lower(), nom)
    # Une lettre ou un chiffre seul reste du texte : {a} n'est pas une touche
    if len(nom) == 1 or analyser_touche(nom) is None:
        return None
    return {"touche": nom} if fois == 1 else {"touche": nom, "fois": min(fois, 100)}


def vers_texte(etapes: list[dict]) -> str:
    """Inverse de vers_etapes, pour modifier un raccourci existant."""
    res = []
    for e in etapes:
        if "coller" in e:
            v = str(e["coller"])
            res.append("{%s}" % v[1:] if re.fullmatch(r"\$[A-Z0-9_]+", v) else v)
        elif "touche" in e:
            fois = int(e.get("fois", 1))
            res.append("{%s %d}" % (e["touche"], fois) if fois != 1 else "{%s}" % e["touche"])
        elif "pause" in e:
            res.append("{Pause %d}" % int(e["pause"]))
    return "".join(res)


def resoudre(etapes: list[dict], parties: dict[str, str]) -> tuple[list[dict], list[str]]:
    """Remplace « $BALISE » par son texte ; renvoie aussi les balises absentes
    (dans ce cas rien ne doit être collé)."""
    res, absentes = [], []
    for e in etapes:
        v = e.get("coller")
        if isinstance(v, str) and re.fullmatch(r"\$[A-Z0-9_]+", v) and v != "$texte":
            if parties.get(v[1:]):
                e = dict(e, coller=parties[v[1:]])
            else:
                absentes.append(v[1:])
        res.append(e)
    return res, absentes
