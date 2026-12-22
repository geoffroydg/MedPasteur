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

import hashlib
import math
import re
import time
from dataclasses import dataclass, field
from typing import Callable, Iterable

__all__ = ["Document", "Memoire", "blocs", "est_prompt", "motif_principal", "lister_documents", "preparer_collage", "remplacer_macros",
           "nettoyer_mise_en_forme", "elements_a_completer", "filtrer_prompt"]

SIGLES = {"ORL", "EPS", "IRM", "ECG", "AVC", "ALD", "BPCO", "HTA", "PMA", "PAI", "MDPH", "EHPAD", "RCP", "K2OJ"}
AUTRES = "Autres documents"  # rubrique des documents sans « groupe »


@dataclass
class Document:
    balise: str
    libelle: str          # nom complet (messages) : « Courrier — Cardiologie »
    texte: str            # texte collé
    etapes: list = field(default_factory=list)
    groupe: str = ""      # rubrique du menu : « Courriers »
    menu: str = ""        # nom dans le menu, sous sa rubrique : « Cardiologie »
    repere: str = ""      # motif, spécialité ou titre
    brut: str = ""        # bloc complet, lignes repères comprises (mode secours Dr Santé)


def _tr(s: str) -> str:
    return (s or "").strip(" \t\r\n")


def est_prompt(texte: str) -> bool:
    """Le prompt (MedPasteur ou Dr Santé) contient toutes les balises, mais aucune consultation."""
    return "JAMAIS INVENTER" in (texte or "").upper()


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


def _resume(texte: str) -> str:
    for l in re.split(r"\r?\n", texte):
        t = l.replace("**", "").strip()
        if t:
            return t
    return ""


def _presenter(repere: str, n: int = 50) -> str:
    """Repère lisible dans le menu : CARDIOLOGIE -> Cardiologie, ORL inchangé, longueur limitée."""
    t = " ".join(nettoyer_mise_en_forme(repere).split())
    if t.isupper():
        t = re.sub(r"\w+", lambda m: m[0] if m[0] in SIGLES else m[0].lower(), t)
        t = t[:1].upper() + t[1:]
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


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
    """Tous les documents du presse-papiers, dans l'ordre du paramétrage,
    ceux d'une même rubrique (« groupe ») réunis."""
    docs: list[Document] = []
    # DRSANTE : bloc de champs du prompt Dr Santé, jamais dans un document
    autres = [d["balise"] for d in definitions] + ["DRSANTE"]
    defaut = AUTRES if any(d.get("groupe") for d in definitions) else ""
    ordre: list[str] = []
    for d in definitions:
        groupe = d.get("groupe") or defaut
        if groupe not in ordre:
            ordre.append(groupe)
        nom = d.get("libelle", d["balise"])
        serie = []
        for b in blocs(texte, d["balise"], autres):
            repere, corps = _ligne_repere(b) if d.get("ligne_repere") else ("", b)
            if d.get("titre"):
                titre, corps = _titre(corps)
                repere = titre or repere
            if d.get("repere", True):
                repere = _presenter(repere or _resume(corps))
            serie.append(Document(d["balise"], nom, corps, list(d.get("etapes") or []), groupe, repere=repere, brut=b))
        for i, doc in enumerate(serie):
            # Numéro seulement si deux documents porteraient le même nom
            homonymes = sum(x.repere == doc.repere for x in serie) > 1
            num = f" {i + 1}/{len(serie)}" if homonymes else ""
            suite = f" — {doc.repere}" if doc.repere else ""
            doc.libelle = nom + num + suite
            # Sous « Courriers », « Cardiologie » suffit
            doc.menu = doc.repere + num if doc.repere and groupe.lower() == nom.lower() + "s" else doc.libelle
        docs += serie
    return sorted(docs, key=lambda x: ordre.index(x.groupe))


def motif_principal(docs: list[Document]) -> str:
    """De quoi reconnaître une synthèse : 1er motif de consultation, sinon 1er document."""
    for d in docs:
        if d.balise == "OBSERVATION" and d.repere:
            return d.repere
    return docs[0].libelle if docs else ""


def _meme_texte(a: str, b: str) -> bool:
    return a.replace("\r\n", "\n").strip() == b.replace("\r\n", "\n").strip()


def _trace(t: str) -> str:
    return hashlib.sha256(t.replace("\r\n", "\n").strip().encode("utf-8", "replace")).hexdigest()


class Memoire:
    """Dernière synthèse Heidi, en mémoire vive seulement et pour une durée limitée.

    SÉCURITÉ PATIENT : après un collage, le presse-papiers ne contient plus la
    synthèse ; elle est reprise ici. Sans limite de durée, on pourrait coller
    un document du patient précédent."""

    DUREE = 15  # minutes

    def __init__(self, duree_minutes=DUREE, horloge: Callable[[], float] = time.time) -> None:
        self._horloge = horloge
        self.regler(duree_minutes)
        self.texte = self.dernier_copie = ""
        # Empreintes (pas les textes) : reconnaître plus tard un texte resté dans le presse-papiers
        self._traces: set[str] = set()
        self.oublier()

    def regler(self, duree_minutes) -> None:
        """Durée en minutes ; 0 = ne rien garder ; valeur illisible = 15."""
        try:
            minutes = float(duree_minutes)
        except (TypeError, ValueError):
            minutes = float(self.DUREE)
        # « nan » ou « inf » n'expireraient jamais
        self.minutes = max(0.0, minutes) if math.isfinite(minutes) else float(self.DUREE)

    def oublier(self) -> None:
        self._traces |= {_trace(t) for t in (self.texte, self.dernier_copie) if t.strip()}
        self.texte = ""
        self.colles: set[int] = set()   # documents déjà collés
        self.dernier_copie = ""         # dernier document mis dans le presse-papiers
        self.vue_a = self._usage = 0.0  # 1re lecture ; dernière utilisation
        self.expiree = False

    def perimee(self) -> bool:
        """Vrai si la synthèse n'a pas servi depuis la durée réglée."""
        return bool(self.texte) and not 0 <= self._horloge() - self._usage < self.minutes * 60

    def purger(self) -> None:
        if self.perimee():
            self.oublier()
            self.expiree = True

    def retenir(self, texte: str) -> None:
        """Nouvelle synthèse, même sans document : la précédente (autre patient) est oubliée."""
        if texte != self.texte:
            self.oublier()
            self.texte, self.vue_a = texte, self._horloge()
        self._usage = self._horloge()

    def documents(self, presse_papiers: str, definitions: list[dict]) -> tuple[list[Document], bool]:
        """(documents, viennent de la mémoire). Le presse-papiers est prioritaire.
        Ouvrir le menu depuis la mémoire ne prolonge pas sa durée."""
        self.purger()
        docs = lister_documents(presse_papiers, definitions)
        if docs:
            self.retenir(presse_papiers)
            return docs, False
        docs = lister_documents(self.texte, definitions)
        return docs, bool(docs)

    def autre_texte(self, presse_papiers: str) -> bool:
        """Vrai si l'utilisateur a copié autre chose depuis (autre patient ?)."""
        return bool(presse_papiers.strip()) and not _meme_texte(presse_papiers, self.dernier_copie)

    def marquer_colle(self, texte: str, i: int) -> None:
        copie = self.dernier_copie
        self.retenir(texte)
        self.dernier_copie = copie
        self.colles.add(i)

    def est_a_nous(self, presse_papiers: str) -> bool:
        """Le presse-papiers contient une synthèse ou un document passé par ici,
        même déjà oublié."""
        return bool(presse_papiers.strip()) and (
            any(t and _meme_texte(presse_papiers, t) for t in (self.texte, self.dernier_copie))
            or _trace(presse_papiers) in self._traces)


def remplacer_macros(t: str, nom_medecin: str) -> str:
    """{MEDECIN} -> nom du médecin réglé dans MedPasteur (sinon mention à compléter)."""
    nom = (nom_medecin or "").strip() or "[À COMPLÉTER : nom du médecin]"
    return re.sub(r"\{\{?MEDECIN\}?\}", lambda m: nom, t or "")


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
