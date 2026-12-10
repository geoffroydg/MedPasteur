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

__all__ = ["Document", "blocs", "lister_documents", "preparer_collage", "remplacer_macros",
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


def _titre(texte: str) -> tuple[str, str]:
    """Retire les lignes « TITRE : » et « SOUS-CATÉGORIE : » ; renvoie (titre, reste)."""
    nl = "\r\n" if "\r\n" in texte else "\n"
    titre, reste = "", []
    for l in re.split(r"\r?\n", texte):
        m = re.match(r"^\s*TITRE\s*:\s*(.+?)\s*$", l, re.I)
        if m and not titre:
            titre = m.group(1).replace("**", "")
        elif not re.match(r"^\s*SOUS[- ]CAT[ÉE]GORIE\s*:", l, re.I):
            reste.append(l)
    return titre, _tr(nl.join(reste))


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
                repere, corps = "", b
            if d.get("titre"):
                titre, corps = _titre(corps)
                repere = titre or repere
            if not repere:
                repere = _resume(corps)
            libelle = d.get("libelle", d["balise"]) + num + (f" — {repere}" if repere else "")
            docs.append(Document(d["balise"], libelle, corps, list(d.get("etapes") or [])))
    return docs


def remplacer_macros(t: str, nom_medecin: str) -> str:
    """{MEDECIN} -> nom du médecin réglé dans MedPasteur (sinon mention à compléter)."""
    return re.sub(r"\{\{?MEDECIN\}?\}", nom_medecin.strip() or "[À COMPLÉTER : nom du médecin]", t or "")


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
    """Éléments OBLIGATOIRES manquants (alerte après collage) :
    - mentions [À COMPLÉTER : élément] laissées par Heidi ;
    - certificat initial de violences : ITT, heure de l'examen, aucune constatation."""
    res = []
    section, vu_constat, constat_remplies = "", False, False
    for ligne in re.split(r"\r?\n", texte or ""):
        t = ligne.strip()
        if not t:
            continue
        if re.match(r"^(Déclarations de la personne examinée|Doléances|Constatations médicales|"
                    r"Examens complémentaires et avis|Conclusion)$", t):
            section = t
            continue
        for m in re.finditer(r"\[\s*[ÀàAa] COMPL[ÉEée]TER\s*:\s*([^\]]+)\]", t):
            extrait = t if len(t) <= 60 else t[:57] + "..."
            res.append(f"{m.group(1).strip()} manquant(e) : {extrait}")
        if "DÉTERMINER PAR LE MÉDECIN]" in t or "déterminer par le médecin]" in t:
            res.append("ITT manquante : sa durée est indispensable au certificat initial")
        elif t.startswith("Je soussigné") and re.search(r"examiné le [^\s,]+ à \[[^\]]*compl", t, re.I):
            res.append("Heure de l'examen : mention obligatoire du certificat initial")
        if section == "Constatations médicales":
            vu_constat = True
            if not re.match(r"^-?\s*\[[^\]]*\]\.?$", t):
                constat_remplies = True
    if vu_constat and not constat_remplies:
        res.append("Aucune constatation médicale : le certificat ne décrit aucun examen ni lésion")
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
