from medpasteur.raccourcis_perso import resoudre, vers_etapes, vers_texte

BALISES = ["OBSERVATION", "KINE"]


def test_ecriture_type_autohotkey():
    texte = "Bonjour {NomPatient},{Entree}{OBSERVATION}{Tab 2}{KINE}{Pause 500}{Ctrl+A}"
    etapes = vers_etapes(texte, BALISES)
    assert etapes == [{"coller": "Bonjour {NomPatient},"}, {"touche": "Entree"}, {"coller": "$OBSERVATION"},
                      {"touche": "Tab", "fois": 2}, {"coller": "$KINE"}, {"pause": 500}, {"touche": "Ctrl+A"}]
    assert vers_texte(etapes) == texte


def test_accolades_ordinaires_restent_du_texte():
    for t in ("{a}", "{MEDECIN}", "{Tab x}", "{", "x } y", "{AUTRE}"):
        assert vers_etapes(t, BALISES) == [{"coller": t}]
    assert vers_etapes("", BALISES) == []


def test_parties_de_la_synthese():
    etapes = vers_etapes("{OBSERVATION}{KINE}", BALISES)
    assert resoudre(etapes, {"OBSERVATION": "Toux", "KINE": "Dos"}) == (
        [{"coller": "Toux"}, {"coller": "Dos"}], [])
    assert resoudre(etapes, {"OBSERVATION": "Toux"})[1] == ["KINE"]
