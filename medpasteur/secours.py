"""Mode secours Dr Santé : ce que fait scripts/DrSante.ahk (dépôt drsante-outils),
pour quand AutoHotkey ne fonctionne pas. Le prompt Heidi de Dr Santé reste le même.

Deux présentations :
- champs séparés (Windows) : mêmes collages et tabulations que DrSante.ahk ;
- zone unique (Mac, Linux) : du collage seulement, sans tabulation.

Non repris : étiquette du carnet de santé et vidage du dossier patient.
Code pur : testé par tests/test_secours.py.
"""
from __future__ import annotations

import re
from dataclasses import replace

__all__ = ["CHAMPS", "est_synthese", "champs", "etapes_consultation", "adapter"]

CHAMPS = ("ANAMNESE", "EXAMEN", "DIAGNOSTIC", "SYNTHESE", "TAILLE", "POIDS", "SATURATION", "PAS", "PAD",
          "FC", "TEMPERATURE", "PERIMETRE_CRANIEN")
CONSTANTES = (("Taille", "TAILLE"), ("Poids", "POIDS"), ("SpO₂", "SATURATION"), ("PAS", "PAS"), ("PAD", "PAD"),
              ("FC", "FC"), ("Température", "TEMPERATURE"), ("Périmètre crânien", "PERIMETRE_CRANIEN"))
# Ordre de saisie dans le formulaire Dr Santé, après la synthèse et 29 tabulations
FORMULAIRE = {
    "adulte": ("TAILLE", "POIDS", "SATURATION", "PAS", "PAD", "FC", "TEMPERATURE"),
    "enfant": ("TAILLE", "POIDS", "SATURATION", "FC", "TEMPERATURE", "PERIMETRE_CRANIEN"),
}
PHRASE_PATIENT = ("Je vous adresse {CivilitePatient} {NomPatient} {PrenomPatient}, né(e) le "
                  "{DateNaissancePatient}, agé(e) de {AgePatient} ")
ORDONNANCES = {"KINE": "Kinésithérapie", "INFIRMIER": "Soins infirmiers", "ORTHOPHONIE": "Orthophonie",
               "PODOLOGIE": "Podologie", "ORTHOPTIE": "Orthoptie", "MATERIEL": "Matériel médical",
               "APA": "Activité physique adaptée", "IMAGERIE": "Imagerie"}
IDENTITE = "{NomPrenomPatient}, né(e) le {DateNaissancePatient},"
JUSTIFIER = ("COURRIER", "PSY", "CERTIFICAT")


def est_synthese(texte: str) -> bool:
    """Toutes les balises présentes : sinon un champ pourrait en avaler un autre."""
    t = (texte or "").upper()
    return all(f"[{c}]" in t for c in CHAMPS)


def champs(texte: str) -> dict[str, str]:
    # Un document sans ---DOC--- ni [FIN_DRSANTE] ne doit pas finir dans le dernier champ
    autres = "|".join(CHAMPS + ("FIN_DRSANTE",) + tuple(ORDONNANCES) + JUSTIFIER)
    res = {}
    for c in CHAMPS:
        m = re.search(rf"\[{c}\][ \t]*\**[ \t]*\r?\n?(.*?)(?=\[(?:{autres})\]|---DOC---|\Z)", texte or "",
                      re.I | re.S)
        res[c] = m.group(1).strip(" \t\r\n*") if m else ""
    return res


def _tab(fois: int = 1, pause: int = 100) -> dict:
    return {"touche": "Tab", "fois": fois, "pause": pause}


def etapes_consultation(valeurs: dict[str, str], mode: str, champs_separes: bool) -> list[dict]:
    if not champs_separes:
        parties = [valeurs[c] for c in CHAMPS[:4] if valeurs[c]]
        constantes = ", ".join(f"{nom} : {valeurs[c]}" for nom, c in CONSTANTES if valeurs[c])
        return [{"coller": "\n\n".join(parties + ([constantes] if constantes else []))}]
    etapes = []
    for c in CHAMPS[:3]:
        etapes += [{"coller": valeurs[c]}, _tab()]
    etapes += [{"coller": valeurs["SYNTHESE"]}, {"pause": 100}, _tab(29, 35), {"pause": 200}]
    for i, c in enumerate(FORMULAIRE[mode]):
        etapes += ([_tab()] if i else []) + [{"coller": valeurs[c]}]
    return etapes


def _lignes(bloc: str) -> list[str]:
    return re.split(r"\r?\n", (bloc or "").replace("**", ""))


def _courrier(bloc: str) -> str:
    reste = "\n".join(re.split(r"\r?\n", bloc)[1:]).strip()  # 1re ligne : la spécialité
    salut = re.search(r"Chère Consœur,\s*Cher Confrère,[ \t]*\n\s*", reste, re.I)
    debut = salut.end() if salut else 0
    qui = re.search(r"qui présente", reste[debut:], re.I)
    # L'identité est toujours ajoutée ; sans « qui présente », rien n'est retiré
    reste = reste[:debut] + PHRASE_PATIENT + reste[debut + (qui.start() if qui else 0):]
    for titre, macro in (("Ses antécédents sont marqués par:", "{ListePathologiesAntecedents}"),
                         ("Ses traitements habituels sont:", "{ListeCompleteTraitements}")):
        reste = re.sub(rf"({re.escape(titre)})[ \t]*\n[ \t]*\n", lambda m: f"{m[1]}\n{macro}\n\n", reste, flags=re.I)
    return reste


def _certificat(bloc: str) -> str:
    """Retire la ligne repère seulement si elle en est une (sinon la 1re phrase serait perdue)."""
    lignes = _lignes(bloc)
    if re.match(r"^\s*(SPORT|EPS|ENFANT MALADE|VIOLENCES|CR[ÈE]CHE|CANTINE|AUTRE)\s*[—–-]", lignes[0], re.I):
        lignes.pop(0)
    texte = re.sub(r"[ \t]*\n[ \t]*@IDENTITE@[ \t]*(?:\n[ \t]*|$)", f" {IDENTITE} ", "\n".join(lignes))
    return texte.replace("@IDENTITE@", IDENTITE).strip()  # @IDENTITE@ : ancien prompt


def _ordonnance(balise: str, bloc: str) -> tuple[str, str, str]:
    """(sous-catégorie, titre, texte), sans les lignes repères."""
    lignes, defaut = _lignes(bloc), ORDONNANCES[balise]
    if balise == "IMAGERIE" and lignes and re.match(
            r"^\s*(?:ORDONNANCE D'IMAGERIE\s*[—–-]\s*)?"
            r"(?:IRM|SCANNER|DOPPLER|[EÉ]CHOGRAPHIE|MAMMOGRAPHIE|RADIOGRAPHIE)\s*$", lignes[0], re.I):
        defaut = re.split(r"[—–-]", lignes.pop(0))[-1].strip().capitalize()
    sous, titre, corps = "", "", []
    for l in lignes:
        t = re.match(r"^\s*TITRE\s*:\s*(.+?)\s*$", l, re.I)
        s = re.match(r"^\s*SOUS[- ]CAT[ÉE]GORIE\s*:\s*(.+?)\s*$", l, re.I)
        if t and not titre:
            titre = t[1]
        elif s and not sous:
            sous = s[1]
        else:
            corps.append(l)
    return sous or defaut, titre or defaut, "\n".join(corps).strip()


def adapter(doc, champs_separes: bool, justifier: bool = True):
    """Un document du menu, tel que Dr Santé l'attend (macros, champs, justification)."""
    if doc.balise in ORDONNANCES:
        sous, titre, texte = _ordonnance(doc.balise, doc.brut)
        etapes = [{"coller": "$texte"}]
        if champs_separes:  # curseur dans « Sous-catégorie »
            etapes = [{"coller": sous}, _tab(1, 120), {"coller": titre}, _tab(5, 60), {"pause": 150}] + etapes
        return replace(doc, texte=texte, etapes=etapes)
    texte = {"COURRIER": _courrier, "CERTIFICAT": _certificat}.get(doc.balise, lambda b: doc.texte)(doc.brut)
    etapes = [{"coller": "$texte"}]
    if champs_separes and justifier and doc.balise in JUSTIFIER:
        etapes += [{"pause": 150}, {"touche": "Ctrl+A"}, {"pause": 80}, {"touche": "Ctrl+J"}, {"pause": 60},
                   {"touche": "Ctrl+End"}]
    return replace(doc, texte=texte, etapes=etapes)
