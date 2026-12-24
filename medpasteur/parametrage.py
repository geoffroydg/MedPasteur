"""Paramétrage : fichier parametrage.json (documents, raccourcis, options).

Le fichier fourni (medpasteur/donnees/parametrage.json) est copié au premier
lancement dans le dossier des réglages de l'utilisateur, où il peut être
modifié sans programmer :
  Windows : %APPDATA%\\MedPasteur\\parametrage.json
  Mac     : ~/Library/Application Support/MedPasteur/parametrage.json
  Portable (portable.txt à côté du logiciel) : dossier « reglages » voisin.
Code pur (hors chemins) : testé par tests/test_parametrage.py.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ACTIONS_ETAPES = ("coller", "touche", "pause")
TOUCHES = {"tab", "entree", "enter", "echap", "esc", "espace", "space", "haut", "up", "bas", "down",
           "gauche", "left", "droite", "right", "debut", "home", "fin", "end", "retour", "backspace",
           "suppr", "delete"} | {f"f{i}" for i in range(1, 13)}
MODIFS = {"ctrl": "ctrl", "control": "ctrl", "contrôle": "ctrl", "alt": "alt", "option": "alt",
          "maj": "shift", "shift": "shift", "cmd": "cmd", "commande": "cmd", "win": "cmd", "windows": "cmd"}
BOUTONS = {"clic molette": "middle", "molette": "middle", "clic milieu": "middle",
           "bouton latéral 1": "x1", "bouton lateral 1": "x1", "bouton latéral 2": "x2", "bouton lateral 2": "x2"}


def dossier_donnees() -> Path:
    """Données fournies (compatible PyInstaller)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "medpasteur" / "donnees"


def dossier_application(executable: str, plateforme: str) -> Path:
    """Dossier où l'utilisateur voit le logiciel : celui du .exe ; sur Mac,
    celui qui contient MedPasteur.app (et non l'intérieur de l'application)."""
    chemin = Path(executable)
    if plateforme == "darwin":
        for parent in chemin.parents:
            if parent.suffix.lower() == ".app":
                return parent.parent
    return chemin.parent


def est_portable() -> bool:
    """Version portable (clé USB) : un fichier portable.txt à côté du logiciel.

    Mac : si macOS lance l'application depuis une copie temporaire
    (« App Translocation »), portable.txt n'y est pas : mode normal.
    """
    if not getattr(sys, "frozen", False):
        return False
    try:
        return (dossier_application(sys.executable, sys.platform) / "portable.txt").is_file()
    except OSError:
        return False


@lru_cache(maxsize=None)
def _inscriptible(dossier: Path) -> bool:
    """Essai réel d'écriture (les droits affichés par Windows sont peu fiables)."""
    try:
        dossier.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=dossier):
            pass
        return True
    except OSError:
        return False


def dossier_reglages() -> Path:
    if est_portable():
        dossier = dossier_application(sys.executable, sys.platform) / "reglages"
        if _inscriptible(dossier):
            return dossier
        # Clé protégée en écriture : dossier à part, jamais les réglages (ni le nom !)
        # du médecin de cet ordinateur
        return _dossier_utilisateur(" Portable")
    return _dossier_utilisateur()


def _dossier_utilisateur(suffixe: str = "") -> Path:
    nom = "MedPasteur" + suffixe
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home())) / nom
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / nom
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / nom.lower()


@dataclass(frozen=True)
class Raccourci:
    modificateurs: frozenset
    touche: str = ""      # clavier : lettre, chiffre ou nom (f2, espace...)
    bouton: str = ""      # souris : middle, x1, x2

    @property
    def souris(self) -> bool:
        return bool(self.bouton)

    def pynput(self) -> str:
        """Format de pynput.keyboard.GlobalHotKeys, ex. '<ctrl>+<alt>+h'."""
        noms = {"espace": "space", "entree": "enter", "echap": "esc", "haut": "up", "bas": "down",
                "gauche": "left", "droite": "right", "debut": "home", "fin": "end", "retour": "backspace",
                "suppr": "delete"}
        parties = [f"<{m}>" for m in sorted(self.modificateurs)]
        t = noms.get(self.touche, self.touche)
        parties.append(t if len(t) == 1 else f"<{t}>")
        return "+".join(parties)

    def __str__(self) -> str:
        noms = {"ctrl": "Ctrl", "alt": "Alt", "shift": "Maj", "cmd": "Cmd"}
        b = {"middle": "Clic molette", "x1": "Bouton latéral 1", "x2": "Bouton latéral 2"}
        mods = [noms[m] for m in ("ctrl", "alt", "shift", "cmd") if m in self.modificateurs]
        return "+".join(mods + [b[self.bouton] if self.bouton else self.touche.upper()])


def analyser_raccourci(texte: str) -> Raccourci | None:
    """'Ctrl+Alt+H', 'Maj+Clic molette', 'Cmd+Maj+F2'... ; None si invalide."""
    if not texte or not texte.strip():
        return None
    parties = [p.strip().lower() for p in texte.split("+")]
    mods, dernier = set(), parties[-1]
    for p in parties[:-1]:
        if p not in MODIFS:
            return None
        mods.add(MODIFS[p])
    if dernier in BOUTONS:
        return Raccourci(frozenset(mods), bouton=BOUTONS[dernier])
    if len(dernier) == 1 and dernier.isalnum() or dernier in TOUCHES:
        # Une lettre seule (même avec Maj) empêcherait d'écrire : Ctrl, Alt ou Cmd exigé
        if len(dernier) == 1 and not mods - {"shift"}:
            return None
        return Raccourci(frozenset(mods), touche=dernier)
    return None


class ErreurParametrage(ValueError):
    pass


def valider(p: dict) -> dict:
    """Vérifie le paramétrage ; message clair en cas d'erreur."""
    if not isinstance(p, dict):
        raise ErreurParametrage("objet JSON attendu")
    docs = p.get("documents")
    if not isinstance(docs, list) or not docs:
        raise ErreurParametrage("« documents » doit être une liste non vide")
    vus = set()
    for i, d in enumerate(docs, 1):
        b = d.get("balise") if isinstance(d, dict) else None
        if not b or not str(b).replace("_", "").isalnum() or b.upper() != b:
            raise ErreurParametrage(f"document {i} : « balise » en MAJUSCULES attendue (ex. COURRIER)")
        if b in vus:
            raise ErreurParametrage(f"balise {b} en double")
        vus.add(b)
        for j, e in enumerate(d.get("etapes") or [], 1):
            _valider_etape(e, f"{b}, étape {j}")
    for cle, val in (p.get("raccourcis") or {}).items():
        if val and analyser_raccourci(val) is None:
            raise ErreurParametrage(f"raccourci « {cle} » invalide : « {val} »")
    _valider_raccourcis_en_plus(p)
    return p


def _valider_etape(e, ou: str) -> None:
    act = [k for k in ACTIONS_ETAPES if isinstance(e, dict) and k in e]
    if len(act) != 1:
        raise ErreurParametrage(f"{ou} : une action parmi coller, touche, pause")
    if act[0] == "touche" and analyser_touche(str(e["touche"])) is None:
        raise ErreurParametrage(f"{ou} : touche inconnue « {e['touche']} »")
    for cle in ("fois", "pause"):  # sinon l'erreur surviendrait au milieu d'un collage
        if cle in e and (type(e[cle]) is not int or e[cle] < 0):
            raise ErreurParametrage(f"{ou} : « {cle} » doit être un nombre entier")


def _valider_raccourcis_en_plus(p: dict) -> None:
    """Mode secours et raccourcis personnels : valides et sans doublon."""
    pris = {analyser_raccourci(v) for v in (p.get("raccourcis") or {}).values() if v}
    secours = p.get("secours_dr_sante") or {}
    if not isinstance(secours, dict):
        raise ErreurParametrage("« secours_dr_sante » : objet attendu")
    noms = secours.get("applications", [])
    if not isinstance(noms, list) or not all(isinstance(a, str) for a in noms):
        raise ErreurParametrage("« secours_dr_sante », applications : liste de noms attendue")
    ajouts = [(secours.get(c), f"secours {c}") for c in ("adulte", "enfant") if secours.get("actif") and secours.get(c)]
    perso = p.get("mes_raccourcis") or []
    if not isinstance(perso, list):
        raise ErreurParametrage("« mes_raccourcis » : liste attendue")
    for i, r in enumerate(perso, 1):
        ou = f"mes_raccourcis {i}"
        if not isinstance(r, dict) or not r.get("etapes") or not isinstance(r["etapes"], list):
            raise ErreurParametrage(f"{ou} : « touches » et « etapes » attendues")
        for j, e in enumerate(r["etapes"], 1):
            _valider_etape(e, f"{ou}, étape {j}")
        ajouts.append((r.get("touches"), ou))
    for texte, ou in ajouts:
        r = analyser_raccourci(texte) if isinstance(texte, str) else None
        if r is None:
            raise ErreurParametrage(f"{ou} : raccourci invalide « {texte} »")
        if r in pris:
            raise ErreurParametrage(f"{ou} : « {texte} » est déjà utilisé")
        pris.add(r)


def analyser_touche(nom: str) -> Raccourci | None:
    """Touche d'une étape : 'Tab', 'Entree', 'Ctrl+A' (lettre seule permise)."""
    n = (nom or "").strip().lower()
    if n in TOUCHES or len(n) == 1 and n.isalnum():
        return Raccourci(frozenset(), touche=n)
    r = analyser_raccourci(nom)
    return r if r and not r.souris else None


def charger(chemin: Path | None = None) -> tuple[dict, Path]:
    """Paramétrage de l'utilisateur (créé au besoin depuis celui fourni)."""
    fourni = dossier_donnees() / "parametrage.json"
    if chemin is None:
        chemin = dossier_reglages() / "parametrage.json"
        if not chemin.exists():
            chemin.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(fourni, chemin)
    with open(chemin, encoding="utf-8-sig") as f:
        p = json.load(f)
    p = migrer(p, chemin if chemin == dossier_reglages() / "parametrage.json" else None)
    return valider(p), chemin


def migrer(p: dict, chemin: Path | None) -> dict:
    """Nouvelle version du paramétrage fourni : la liste des documents (liée au
    prompt fourni) est mise à jour ; raccourcis et réglages du poste conservés."""
    if not isinstance(p, dict):
        raise ErreurParametrage("objet JSON attendu")
    with open(dossier_donnees() / "parametrage.json", encoding="utf-8-sig") as f:
        fourni = json.load(f)
    if int(p.get("version", 1)) >= int(fourni.get("version", 1)):
        return p
    # Ancien raccourci d'origine (Ctrl+H efface une lettre sur Mac) : remplacé, sauf s'il a été choisi
    rc = p.get("raccourcis")
    if isinstance(rc, dict) and rc.get("menu_clavier") == "Ctrl+Alt+H":
        nouveau = fourni["raccourcis"]["menu_clavier"]
        pris = [r.get("touches") for r in p.get("mes_raccourcis") or [] if isinstance(r, dict)]
        if analyser_raccourci(nouveau) not in [analyser_raccourci(t or "") for t in pris]:
            rc["menu_clavier"] = nouveau
    p["documents"] = fourni["documents"]
    p["version"] = fourni["version"]
    for k, v in fourni.items():
        p.setdefault(k, v)
    if chemin is not None:
        chemin.write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p


def chemin_prompt(p: dict) -> Path:
    """Par priorité : prompt personnel des réglages, dernier prompt mis à jour
    en ligne (voir maj_prompt), prompt fourni avec le logiciel."""
    nom = p.get("prompt", "prompt_heidi.txt")
    for chemin in (dossier_reglages() / nom, dossier_reglages() / "prompt_synchronise.txt"):
        if chemin.exists():
            return chemin
    return dossier_donnees() / nom


def enregistrer_valeur(chemin: Path, cle: str, valeur) -> None:
    """Modifie une valeur du paramétrage de l'utilisateur (le reste est conservé)."""
    with open(chemin, encoding="utf-8-sig") as f:
        p = json.load(f)
    p[cle] = valeur
    valider(p)
    tmp = chemin.with_suffix(".tmp")
    tmp.write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, chemin)

