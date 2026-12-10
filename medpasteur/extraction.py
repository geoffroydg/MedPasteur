"""Lecture des documents balisés dans la synthèse Heidi.

Code pur (aucune dépendance système) : testé par tests/test_extraction.py.
Format attendu dans la synthèse :

    [COURRIER]
    CARDIOLOGIE            <- ligne repère (facultative) : affichée dans le menu
    Chère Consœur, ...
    [FIN_COURRIER]
    ---DOC---

Si Heidi oublie [FIN_...], le document s'arrête à ---DOC---, à la balise
d'un autre document ou à la fin du texte.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

__all__ = ["Document", "blocs", "lister_documents", "preparer_collage",
           "nettoyer_mise_en_forme", "elements_a_completer", "filtrer_prompt"]


@dataclass
class Document:
    balise: str
    libelle: str          # texte affiché dans le menu
    texte: str            # texte collé
    etapes: list = field(default_factory=list)


def _tr(s: str) -> str:
    return (s or "").strip(" \t\r\n")


def blocs(texte: str, balise: str, autres: Iterable[str]) -> list[str]:
    """Contenu de tous les blocs [BALISE]...[FIN_BALISE] (non vides)."""
    if not texte:
        return []
    a = "|".join(re.escape(x) for x in autres)
    b = re.escape(balise)
    motif = (r"^[ \t]*\**[ \t]*\[" + b + r"\][ \t]*\**[ \t]*\r?\n(.*?)"
             r"(?=^[ \t]*\**[ \t]*(?:\[FIN_" + b + r"\]|---DOC---|\[(?:" + a + r")\])|\Z)")
    res = []
    for m in re.finditer(motif, texte, re.I | re.S | re.M):
        c = _tr(m.group(1))
        if c:
            res.append(c)
    return res


def _ligne_repere(bloc: str) -> tuple[str, str]:
    """Sépare la 1re ligne (repère du menu) du reste."""
    parts = re.split(r"\r?\n", bloc, maxsplit=1)
    return parts[0].replace("**", "").strip(), _tr(parts[1] if len(parts) > 1 else "")


def _resume(texte: str, n: int = 50) -> str:
    for l in re.split(r"\r?\n", texte):
        t = l.replace("**", "").strip()
        if t:
            return t if len(t) <= n else t[: n - 3] + "..."
    return ""


def lister_documents(texte: str, definitions: list[dict]) -> list[Document]:
    """Tous les documents du presse-papiers, dans l'ordre du paramétrage."""
    docs: list[Document] = []
    autres = [d["balise"] for d in definitions]
    for d in definitions:
        trouves = blocs(texte, d["balise"], autres)
        for i, b in enumerate(trouves):
            num = f" {i + 1}/{len(trouves)}" if len(trouves) > 1 else ""
            if d.get("ligne_repere"):
                repere, corps = _ligne_repere(b)
            else:
                repere, corps = _resume(b), b
            libelle = d.get("libelle", d["balise"]) + num + (f" — {repere}" if repere else "")
            docs.append(Document(d["balise"], libelle, corps, list(d.get("etapes") or [])))
    return docs


def nettoyer_mise_en_forme(t: str) -> str:
    """Retire **gras**, __gras__, <u>souligné</u>, *italique*, _italique_, # titres."""
    t = re.sub(r"</?(u|b|i|em|strong|span|mark)\b[^>]*>", "", t, flags=re.I)
    t = t.replace("**", "").replace("__", "")
    t = re.sub(r"(?<![\w*])\*(?=\S)([^*\r\n]+?)(?<=\S)\*(?![\w*])", r"\1", t)
    t = re.sub(r"(?<![\w_])_(?=\S)([^_\r\n]+?)(?<=\S)_(?![\w_])", r"\1", t)
    t = re.sub(r"^[ \t]*#{1,6}[ \t]+", "", t, flags=re.M)
    return t


def preparer_collage(t: str, garder_mise_en_forme: bool = False) -> str:
    t = re.sub(r"\{\{(\w+)\}\}", r"{\1}", t or "")
    return t if garder_mise_en_forme else nettoyer_mise_en_forme(t)


def elements_a_completer(texte: str) -> list[str]:
    """Mentions [À COMPLÉTER : ...] laissées par Heidi (élément obligatoire non dit)."""
    res = []
    for ligne in re.split(r"\r?\n", texte or ""):
        t = ligne.strip()
        for m in re.finditer(r"\[\s*[ÀàAa] COMPL[ÉEée]TER\s*:\s*([^\]]+)\]", t):
            extrait = t if len(t) <= 60 else t[:57] + "..."
            res.append(f"{m.group(1).strip()} : {extrait}")
    return res


def filtrer_prompt(prompt: str, options: dict[str, bool]) -> str:
    """Blocs facultatifs du prompt : #@NOM_DEBUT ... #@NOM_FIN, gardés si options[NOM]."""
    sortie, saute = [], []
    for l in re.split(r"\r?\n", prompt):
        m = re.match(r"^#@(\w+)_(DEBUT|FIN)\s*$", l)
        if m:
            if m.group(2) == "DEBUT":
                saute.append(not options.get(m.group(1).lower(), False))
            elif saute:
                saute.pop()
            continue
        if not any(saute):
            sortie.append(l)
    return "\n".join(sortie).rstrip("\r\n")
