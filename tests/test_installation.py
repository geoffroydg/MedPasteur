import hashlib
import io
import tarfile
import zipfile

import pytest

from medpasteur import installation as inst


def archive(plateforme):
    tampon = io.BytesIO()
    if plateforme == "win32":
        with zipfile.ZipFile(tampon, "w") as z:
            z.writestr("MedPasteur.exe", b"neuf")
    else:
        with tarfile.open(fileobj=tampon, mode="w:gz") as t:
            info = tarfile.TarInfo("MedPasteur/MedPasteur")
            info.size = 4
            t.addfile(info, io.BytesIO(b"neuf"))
    return tampon.getvalue()


@pytest.mark.parametrize("plateforme, nom", [("win32", "MedPasteur.exe"), ("linux", "MedPasteur")])
def test_remplace_le_seul_logiciel(tmp_path, plateforme, nom):
    exe = tmp_path / nom
    exe.write_bytes(b"vieux")
    (tmp_path / "portable.txt").write_text("cle")
    contenu = archive(plateforme)
    liste = f"{hashlib.sha256(contenu).hexdigest()}  {inst.ARCHIVES[plateforme]}\n"
    nouveau = inst.preparer(str(exe), plateforme, lambda u: liste, lambda u, v: v.write_bytes(contenu))
    assert exe.read_bytes() == b"vieux"  # rien n'est remplacé avant « installer »
    inst.installer(nouveau, str(exe), plateforme)
    assert exe.read_bytes() == b"neuf"
    assert (tmp_path / (nom + ".ancien")).read_bytes() == b"vieux"
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted([nom, nom + ".ancien", "portable.txt"])


def test_fichier_abime_refuse(tmp_path):
    exe = tmp_path / "MedPasteur.exe"
    exe.write_bytes(b"vieux")
    liste = "0" * 64 + "  MedPasteur-Windows.zip"
    with pytest.raises(ValueError):
        inst.preparer(str(exe), "win32", lambda u: liste, lambda u, v: v.write_bytes(archive("win32")))
    assert exe.read_bytes() == b"vieux" and list(tmp_path.iterdir()) == [exe]


def test_echec_du_remplacement_remet_l_ancien(tmp_path):
    exe = tmp_path / "MedPasteur"
    exe.write_bytes(b"vieux")
    with pytest.raises(OSError):
        inst.remplacer(exe, tmp_path / "absent")
    assert exe.read_bytes() == b"vieux"


def test_cible_mac_et_pas_de_mise_a_jour_en_developpement():
    assert inst.cible("/Applications/MedPasteur.app/Contents/MacOS/MedPasteur", "darwin").name == "MedPasteur.app"
    assert not inst.possible()
