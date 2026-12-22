"""Version portable et lancement au démarrage (testables sous Linux)."""
import plistlib
import sys

import pytest

from medpasteur import demarrage, parametrage


@pytest.fixture
def fige(monkeypatch, tmp_path):
    """Simule le logiciel fabriqué, posé dans tmp_path."""
    def installer(plateforme="win32", portable=True):
        exe = tmp_path / ("MedPasteur.app/Contents/MacOS/MedPasteur" if plateforme == "darwin"
                          else "MedPasteur.exe")
        if portable:
            (tmp_path / "portable.txt").write_text("")
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "executable", str(exe))
        monkeypatch.setattr(sys, "platform", plateforme)
        return exe
    return installer


@pytest.mark.parametrize("plateforme", ["win32", "darwin"])
def test_portable_reglages_a_cote(fige, tmp_path, plateforme):
    fige(plateforme)
    assert parametrage.est_portable()
    assert parametrage.dossier_reglages() == tmp_path / "reglages"
    assert not demarrage.disponible()


def test_mac_marqueur_dans_application_ignore(fige, tmp_path):
    exe = fige("darwin", portable=False)
    exe.parent.mkdir(parents=True)
    (exe.parent / "portable.txt").write_text("")
    assert not parametrage.est_portable()


@pytest.mark.parametrize("plateforme", ["win32", "darwin"])
def test_installe(fige, tmp_path, plateforme):
    fige(plateforme, portable=False)
    assert not parametrage.est_portable()
    assert parametrage.dossier_reglages() != tmp_path / "reglages"
    assert demarrage.disponible()


def test_developpement_mode_normal(monkeypatch, tmp_path):
    (tmp_path / "portable.txt").write_text("")
    monkeypatch.setattr(sys, "executable", str(tmp_path / "python"))
    assert not parametrage.est_portable()
    assert not demarrage.disponible()
    assert not demarrage.actif()
    with pytest.raises(OSError):
        demarrage.regler(True)


def test_cle_non_inscriptible_dossier_habituel(fige, tmp_path):
    fige()
    (tmp_path / "reglages").write_text("")  # un fichier empêche de créer le dossier
    assert parametrage.est_portable()
    # Jamais les réglages du médecin de l'ordinateur (son nom signerait les documents)
    assert parametrage.dossier_reglages().name == "MedPasteur Portable"


def test_launchagent_mac(fige, monkeypatch, tmp_path):
    exe = fige("darwin", portable=False)
    plist = tmp_path / "LaunchAgents" / "fr.medpasteur.app.plist"
    monkeypatch.setattr(demarrage, "chemin_plist", lambda: plist)
    monkeypatch.setattr(demarrage, "emplacement_provisoire", lambda e: False)
    assert not demarrage.actif()
    demarrage.regler(True)
    assert demarrage.actif()
    p = plistlib.loads(plist.read_bytes())
    assert p["Label"] == "fr.medpasteur.app" and p["RunAtLoad"]
    assert p["ProgramArguments"] == ["/usr/bin/open", "-g", str(exe.parents[2]), "--args", demarrage.ARGUMENT]
    demarrage.regler(False)
    demarrage.regler(False)
    assert not demarrage.actif()


def test_emplacements_provisoires_et_commande():
    assert demarrage.emplacement_provisoire("/Volumes/MedPasteur/MedPasteur.app/Contents/MacOS/MedPasteur")
    assert demarrage.emplacement_provisoire("/private/var/folders/x/AppTranslocation/1/d/MedPasteur.app")
    assert not demarrage.emplacement_provisoire("/Applications/MedPasteur.app/Contents/MacOS/MedPasteur")
    assert demarrage.commande_windows(r"C:\Mon dossier\MedPasteur.exe") == r'"C:\Mon dossier\MedPasteur.exe" --cache'
