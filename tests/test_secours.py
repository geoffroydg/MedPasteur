import json
from pathlib import Path

import pytest

from medpasteur import extraction, secours
from medpasteur.parametrage import ErreurParametrage, analyser_raccourci, analyser_touche, valider

P = json.loads((Path(__file__).parent.parent / "medpasteur" / "donnees" / "parametrage.json").read_text("utf-8"))

VALEURS = {c: c.lower() for c in secours.CHAMPS}
SYNTHESE = "\n".join(f"[{c}]\n{v}\n" for c, v in VALEURS.items()) + "[FIN_DRSANTE]\n"


def test_champs():
    assert secours.est_synthese(SYNTHESE) and secours.champs(SYNTHESE) == VALEURS
    assert not secours.est_synthese(SYNTHESE.replace("[PAD]", ""))
    vide = SYNTHESE.replace("\nexamen\n", "\n\n")
    assert secours.champs(vide)["EXAMEN"] == "" and secours.champs(vide)["ANAMNESE"] == "anamnese"


def colles(etapes):
    return [e["coller"] for e in etapes if "coller" in e]


@pytest.mark.parametrize("mode, attendus, tabs", [
    ("adulte", ["taille", "poids", "saturation", "pas", "pad", "fc", "temperature"], 3 + 29 + 6),
    ("enfant", ["taille", "poids", "saturation", "fc", "temperature", "perimetre_cranien"], 3 + 29 + 5),
])
def test_consultation_windows_comme_autohotkey(mode, attendus, tabs):
    etapes = secours.etapes_consultation(VALEURS, mode, True)
    assert colles(etapes) == ["anamnese", "examen", "diagnostic", "synthese"] + attendus
    assert sum(e.get("fois", 1) for e in etapes if "touche" in e) == tabs


def test_consultation_zone_unique():
    valeurs = dict(VALEURS, EXAMEN="", PAD="", PERIMETRE_CRANIEN="")
    etapes = secours.etapes_consultation(valeurs, "adulte", False)
    assert len(etapes) == 1
    texte = etapes[0]["coller"]
    assert texte.startswith("anamnese\n\ndiagnostic\n\nsynthese\n\nTaille : taille") and "PAD" not in texte


DOCS = """[COURRIER]
CARDIOLOGIE

Chère Consœur, Cher Confrère,

Je vous adresse un patient qui présente une douleur.

Ses antécédents sont marqués par:

Ses traitements habituels sont:

Merci.
[FIN_COURRIER]
---DOC---
[IMAGERIE]
RADIOGRAPHIE
SOUS-CATÉGORIE : Radiographie
TITRE : Radiographie thoracique
Merci de pratiquer :
- radiographie thoracique
[FIN_IMAGERIE]
"""


def doc(balise):
    return next(d for d in extraction.lister_documents(DOCS, P["documents"]) if d.balise == balise)


def test_courrier():
    d = secours.adapter(doc("COURRIER"), True)
    assert d.texte.startswith("Chère Consœur") and "{NomPatient}" in d.texte
    assert "un patient" not in d.texte and "qui présente une douleur." in d.texte
    assert "{ListePathologiesAntecedents}" in d.texte and "{ListeCompleteTraitements}" in d.texte
    assert "CARDIOLOGIE" not in d.texte
    assert [e["touche"] for e in d.etapes if "touche" in e] == ["Ctrl+A", "Ctrl+J", "Ctrl+End"]
    assert secours.adapter(doc("COURRIER"), False).etapes == [{"coller": "$texte"}]


def test_ordonnance():
    d = secours.adapter(doc("IMAGERIE"), True)
    assert colles(d.etapes) == ["Radiographie", "Radiographie thoracique", "$texte"]
    assert [e["fois"] for e in d.etapes if "touche" in e] == [1, 5]
    assert d.texte.startswith("Merci de pratiquer") and "TITRE" not in d.texte
    assert secours.adapter(doc("IMAGERIE"), False).etapes == [{"coller": "$texte"}]


def test_touches_et_reglages_fournis():
    for t in ("Tab", "Ctrl+A", "Ctrl+J", "Ctrl+End"):
        assert analyser_touche(t)
    s = P["secours_dr_sante"]
    assert s["actif"] is False and analyser_raccourci(s["adulte"]) and analyser_raccourci(s["enfant"])
    valider(P)


@pytest.mark.parametrize("perso", [
    [{"touches": "v", "etapes": [{"coller": "x"}]}],
    [{"touches": "F9", "etapes": []}],
    [{"touches": "F9", "etapes": [{"rien": 1}]}],
    [{"touches": "Maj+Clic molette", "etapes": [{"coller": "x"}]}],  # déjà pris par le menu
])
def test_mes_raccourcis_refuses(perso):
    with pytest.raises(ErreurParametrage):
        valider(dict(P, mes_raccourcis=perso))


def adapter_bloc(balise, bloc):
    texte = f"[{balise}]\n{bloc}\n[FIN_{balise}]\n"
    return secours.adapter(extraction.lister_documents(texte, P["documents"])[0], True)


def test_courrier_sans_qui_presente_garde_identite_et_texte():
    t = adapter_bloc("COURRIER", "ORL\nChère Consœur, Cher Confrère,\n\nMerci de voir ce patient.").texte
    assert t == f"Chère Consœur, Cher Confrère,\n\n{secours.PHRASE_PATIENT}Merci de voir ce patient."


def test_certificat_sans_ligne_repere_ne_perd_rien():
    phrase = "Je soussigné {AuteurNomLong}, certifie avoir examiné {NomPrenomPatient}."
    assert adapter_bloc("CERTIFICAT", phrase + "\nSuite.").texte == phrase + "\nSuite."
    assert adapter_bloc("CERTIFICAT", "**CRÈCHE — ADMISSION**\n" + phrase).texte == phrase
    assert adapter_bloc("CERTIFICAT", "AUTRE — X\nexaminé\n@IDENTITE@\nce jour").texte == \
        f"examiné {secours.IDENTITE} ce jour"


def test_imagerie_ancien_repere():
    d = adapter_bloc("IMAGERIE", "ORDONNANCE D'IMAGERIE — SCANNER\nMerci")
    assert colles(d.etapes) == ["Scanner", "Scanner", "$texte"] and d.texte == "Merci"


def test_documents_et_champs_ne_se_melangent_pas():
    sans_fin = SYNTHESE.replace("[FIN_DRSANTE]", "[COURRIER]\nORL\nBonjour")
    assert secours.champs(sans_fin)["PERIMETRE_CRANIEN"] == "perimetre_cranien"
    docs = extraction.lister_documents("[KINE]\nTITRE : Dos\nSéances\n[DRSANTE]\n" + SYNTHESE, P["documents"])
    assert [d.texte for d in docs] == ["Séances"]


def test_prompt_reconnu():
    assert extraction.est_prompt("... Ne jamais inventer, ...") and not extraction.est_prompt(SYNTHESE)


def test_synthese_sans_document_oublie_le_patient_precedent():
    m = extraction.Memoire()
    m.documents(DOCS, P["documents"])
    m.retenir(SYNTHESE)
    assert m.documents(SYNTHESE, P["documents"]) == ([], False) and m.est_a_nous(SYNTHESE)


@pytest.mark.parametrize("etape", [{"touche": "Tab", "fois": "trois"}, {"pause": -1}, {"pause": "x"}])
def test_nombres_invalides_refuses(etape):
    with pytest.raises(ErreurParametrage):
        valider(dict(P, mes_raccourcis=[{"touches": "F9", "etapes": [etape]}]))


def test_touches_francaises_pour_pynput():
    assert analyser_raccourci("Ctrl+Fin").pynput() == "<ctrl>+<end>"
    assert analyser_raccourci("Ctrl+Suppr").pynput() == "<ctrl>+<delete>"
