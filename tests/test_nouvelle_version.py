import pytest

from medpasteur import __version__, nouvelle_version as nv


def test_version_locale(tmp_path):
    assert nv.version_locale(tmp_path) is None
    (tmp_path / "build.txt").write_text("12\n", encoding="utf-8")
    assert nv.version_locale(tmp_path) == f"{__version__}.12"


@pytest.mark.parametrize("publiee, attendu", [
    ("0.5.0.10\n", "0.5.0.10"), ("0.6.0.1", "0.6.0.1"), ("0.5.0.9", None), ("0.5.0.2", None),
    ("<html>Not Found</html>", None), ("", None),
])
def test_chercher(publiee, attendu):
    assert nv.chercher("0.5.0.9", lambda url: publiee) == attendu


def test_sans_internet_ou_en_developpement():
    def panne(url):
        raise OSError("hors ligne")

    assert nv.chercher("0.5.0.9", panne) is None
    assert nv.chercher(None, lambda url: "9.0.0") is None


def test_fichiers():
    assert nv.fichier(True, False, False) == "MedPasteur-Installation.exe"
    assert nv.fichier(False, True, True) == "MedPasteur-Portable-Mac.zip"
    assert "reglages" in nv.consignes(True, False, True)
