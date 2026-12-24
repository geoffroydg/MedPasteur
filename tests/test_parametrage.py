import json
from pathlib import Path

import pytest

from medpasteur.parametrage import ErreurParametrage, analyser_raccourci, analyser_touche, valider

FOURNI = Path(__file__).parent.parent / "medpasteur" / "donnees" / "parametrage.json"


def test_parametrage_fourni_valide():
    p = valider(json.loads(FOURNI.read_text(encoding="utf-8")))
    assert analyser_raccourci(p["raccourcis"]["menu_clavier"]).pynput() == "<alt>+<ctrl>+x"


@pytest.mark.parametrize("texte, attendu", [
    ("Ctrl+Alt+H", "Ctrl+Alt+H"), ("Maj+Clic molette", "Maj+Clic molette"),
    ("cmd+maj+f2", "Maj+Cmd+F2"), ("Win+Bouton latéral 1", "Cmd+Bouton latéral 1"), ("F9", "F9"),
])
def test_raccourcis_valides(texte, attendu):
    assert str(analyser_raccourci(texte)) == attendu


@pytest.mark.parametrize("texte", ["", "v", "Maj+V", "Truc+V", "Ctrl+", "Ctrl+Inconnue"])
def test_raccourcis_invalides(texte):
    assert analyser_raccourci(texte) is None


def test_touches_d_etape():
    assert analyser_touche("Tab") and analyser_touche("a") and analyser_touche("Ctrl+A")
    assert analyser_touche("Clic molette") is None


def base(**k):
    p = {"documents": [{"balise": "COURRIER"}]}
    p.update(k)
    return p


@pytest.mark.parametrize("p, msg", [
    ({"documents": []}, "liste non vide"),
    ({"documents": [{"balise": "courrier"}]}, "MAJUSCULES"),
    ({"documents": [{"balise": "A"}, {"balise": "A"}]}, "double"),
    ({"documents": [{"balise": "A", "etapes": [{"touche": "Truc"}]}]}, "touche inconnue"),
    ({"documents": [{"balise": "A", "etapes": [{"rien": 1}]}]}, "une action"),
    (base(raccourcis={"menu_clavier": "v"}), "invalide"),
])
def test_erreurs_lisibles(p, msg):
    with pytest.raises(ErreurParametrage, match=msg):
        valider(p)


def test_migration_v1_vers_v2(tmp_path, monkeypatch):
    """Un paramétrage de la v0.1 reçoit la nouvelle liste de documents, garde ses raccourcis."""
    from medpasteur.parametrage import migrer
    ancien = {"version": 1, "raccourcis": {"menu_clavier": "F9"},
              "documents": [{"balise": "BIOLOGIE"}, {"balise": "ARRET"}]}
    chemin = tmp_path / "parametrage.json"
    p = migrer(ancien, chemin)
    balises = [d["balise"] for d in p["documents"]]
    assert "OBSERVATION" in balises and "BIOLOGIE" not in balises
    assert p["raccourcis"]["menu_clavier"] == "F9" and p["nom_medecin"] == ""
    assert json.loads(chemin.read_text(encoding="utf-8"))["version"] == p["version"]
    assert migrer(p, None) is p


def test_migration_v3_garde_les_reglages(tmp_path):
    from medpasteur.parametrage import migrer
    ancien = {"version": 3, "nom_medecin": "Docteur DUPONT Jean", "raccourcis": {"menu_clavier": "F9", "menu_souris": ""},
              "collage_automatique": False, "garder_mise_en_forme": True, "applications_autorisees": ["Weda.exe"],
              "mise_a_jour_prompt": False, "documents": [{"balise": "OBSERVATION", "libelle": "Ancien"}]}
    garde = {k: v for k, v in ancien.items() if k not in ("version", "documents")}
    p = migrer(dict(ancien), tmp_path / "parametrage.json")
    assert {k: p[k] for k in garde} == garde
    assert p["version"] == 6 and p["documents"][0]["groupe"] == "Consultation"
    assert p["mise_en_forme"] == "auto" and p["duree_memoire_minutes"] == 15


@pytest.mark.parametrize("ancien, attendu", [("Ctrl+Alt+H", "Ctrl+Alt+X"), ("F9", "F9")])
def test_migration_ancien_raccourci(tmp_path, ancien, attendu):
    from medpasteur.parametrage import migrer
    p = migrer({"version": 5, "raccourcis": {"menu_clavier": ancien}}, tmp_path / "parametrage.json")
    assert p["raccourcis"]["menu_clavier"] == attendu
