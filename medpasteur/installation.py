"""Mise à jour automatique : télécharger la version publiée, la vérifier, remplacer
le logiciel (et lui seul : réglages et « portable.txt » ne sont jamais touchés).

L'ancien logiciel est gardé sous le nom « ….ancien » jusqu'au lancement suivant.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import ssl
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

from .maj_prompt import telecharger
from .nouvelle_version import BASE

URL_EMPREINTES = BASE + "empreintes.txt"
ARCHIVES = {"win32": "MedPasteur-Windows.zip", "darwin": "MedPasteur-Mac.zip",
            "linux": "MedPasteur-Linux.tar.gz"}
TAILLE_MAX = 300 * 1024 * 1024


def cible(executable: str, plateforme: str) -> Path:
    """Ce qu'on remplace : MedPasteur.app sur Mac, sinon le fichier exécutable."""
    chemin = Path(executable)
    if plateforme == "darwin":
        for parent in chemin.parents:
            if parent.suffix.lower() == ".app":
                return parent
    return chemin


def possible(executable: str | None = None) -> bool:
    """Faux hors logiciel fabriqué, ou dans un emplacement en lecture seule
    (image disque, « App Translocation », clé protégée, Program Files)."""
    executable = executable or sys.executable
    if not getattr(sys, "frozen", False) or sys.platform not in ARCHIVES:
        return False
    if "/AppTranslocation/" in executable:
        return False
    try:
        with tempfile.TemporaryFile(dir=cible(executable, sys.platform).parent):
            return True
    except OSError:
        return False


def empreinte_attendue(liste: str, nom: str) -> str:
    """Ligne « sha256  nom » du fichier publié ; ValueError si elle manque."""
    for ligne in liste.splitlines():
        parties = ligne.split()
        if len(parties) == 2 and parties[1].lstrip("*") == nom and len(parties[0]) == 64:
            return parties[0].lower()
    raise ValueError(f"empreinte absente : {nom}")


def _enregistrer(url: str, vers: Path) -> None:
    contexte = ssl.create_default_context()
    try:
        import certifi
        contexte.load_verify_locations(certifi.where())
    except ImportError:
        pass
    total = 0
    with urllib.request.urlopen(url, timeout=30, context=contexte) as r, open(vers, "wb") as f:
        while bloc := r.read(1 << 16):
            total += len(bloc)
            if total > TAILLE_MAX:
                raise ValueError("fichier trop gros")
            f.write(bloc)


def extraire(archive: Path, dossier: Path, plateforme: str) -> Path:
    """Sort le seul logiciel de l'archive (jamais un chemin choisi par l'archive)."""
    if plateforme == "darwin":  # « ditto » garde les liens et les droits de l'application
        subprocess.run(["/usr/bin/ditto", "-x", "-k", str(archive), str(dossier)], check=True)
        nouveau = dossier / "MedPasteur.app"
        if not (nouveau / "Contents" / "MacOS" / "MedPasteur").is_file():
            raise ValueError("application absente de l'archive")
        return nouveau
    nom = "MedPasteur.exe" if plateforme == "win32" else "MedPasteur"
    nouveau = dossier / nom
    if plateforme == "win32":
        with zipfile.ZipFile(archive) as z, z.open(nom) as source, open(nouveau, "wb") as f:
            shutil.copyfileobj(source, f)
    else:
        with tarfile.open(archive) as t, t.extractfile("MedPasteur/MedPasteur") as source, \
                open(nouveau, "wb") as f:
            shutil.copyfileobj(source, f)
        nouveau.chmod(0o755)
    return nouveau


def _supprimer(chemin: Path) -> None:
    if chemin.is_dir() and not chemin.is_symlink():
        shutil.rmtree(chemin, ignore_errors=True)
    else:
        try:
            chemin.unlink()
        except OSError:  # absent, ou encore en cours d'utilisation (Windows)
            pass


def remplacer(ancien: Path, nouveau: Path) -> None:
    """Met « nouveau » à la place ; en cas d'échec, « ancien » est remis."""
    garde = ancien.with_name(ancien.name + ".ancien")
    _supprimer(garde)
    os.replace(ancien, garde)
    try:
        os.replace(nouveau, ancien)
    except OSError:
        os.replace(garde, ancien)
        raise


def preparer(executable: str | None = None, plateforme: str | None = None,
             lire: Callable[[str], str] = telecharger,
             enregistrer: Callable[[str, Path], None] = _enregistrer) -> Path:
    """Télécharge et vérifie la nouvelle version à côté de l'actuelle, sans rien remplacer.
    OSError / ValueError si impossible."""
    plateforme = plateforme or sys.platform
    actuel = cible(executable or sys.executable, plateforme)
    nom = ARCHIVES[plateforme]
    attendue = empreinte_attendue(lire(URL_EMPREINTES), nom)
    dossier = actuel.parent / ".medpasteur-maj"
    _supprimer(dossier)
    dossier.mkdir()
    try:
        archive = dossier / nom
        enregistrer(BASE + nom, archive)
        with open(archive, "rb") as f:
            obtenue = hashlib.file_digest(f, "sha256").hexdigest()
        if obtenue != attendue:
            raise ValueError("fichier téléchargé abîmé ou incomplet")
        return extraire(archive, dossier, plateforme)
    except Exception as e:
        _supprimer(dossier)
        raise ValueError(str(e)) from e


def installer(nouveau: Path, executable: str | None = None, plateforme: str | None = None) -> None:
    plateforme = plateforme or sys.platform
    remplacer(cible(executable or sys.executable, plateforme), nouveau)
    _supprimer(nouveau.parent)


def nettoyer(executable: str | None = None, plateforme: str | None = None) -> None:
    """Au lancement : retire l'ancienne version et les restes d'un téléchargement."""
    if not getattr(sys, "frozen", False):
        return
    actuel = cible(executable or sys.executable, plateforme or sys.platform)
    _supprimer(actuel.with_name(actuel.name + ".ancien"))
    _supprimer(actuel.parent / ".medpasteur-maj")


def relancer(arguments: list[str]) -> None:
    actuel = cible(sys.executable, sys.platform)
    if sys.platform == "darwin":
        commande = ["/usr/bin/open", "-n", str(actuel), "--args", *arguments]
    else:
        commande = [str(actuel), *arguments]
    # PyInstaller : sans cela, la nouvelle version réutiliserait les fichiers de l'ancienne
    subprocess.Popen(commande, env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
