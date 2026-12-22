"""Tests sur une synthèse FICTIVE : aucune donnée patient."""
import json
from pathlib import Path

from medpasteur import extraction as ex

DOCS = json.loads((Path(__file__).parent.parent / "medpasteur" / "donnees" / "parametrage.json")
                  .read_text(encoding="utf-8"))["documents"]

SYNTHESE = (
    "Préambule libre\r\n"
    "[OBSERVATION]\r\nToux\r\n- Toux **sèche** depuis 3 jours\r\n- Examen: auscultation normale\r\n"
    "-> RHINOPHARYNGITE ; surveillance\r\n[FIN_OBSERVATION]\r\n---DOC---\r\n"
    "[COURRIER]\r\nCARDIOLOGIE\r\nChère Consœur,\r\nqui présente une dyspnée.\r\n{MEDECIN}\r\n[FIN_COURRIER]\r\n---DOC---\r\n"
    "**[COURRIER]**\r\nPNEUMOLOGIE\r\nTexte 2\r\n[FIN_COURRIER]\r\n---DOC---\r\n"
    "[KINE]\r\nSOUS-CATÉGORIE : Rééducation\r\nTITRE : Rééducation lombaire\r\n"
    "A faire pratiquer par masseur kinésithérapeute :\r\n- Rééducation d'une affection du rachis lombo-sacré\r\n[FIN_KINE]\r\n---DOC---\r\n"
    "[PSY]\r\nMadame, Monsieur,\r\nJe vous adresse\r\n[FIN_PSY]\r\n---DOC---\r\n"
    "[CERTIFICAT]\r\nEPS — INAPTITUDE\r\nJe soussigné {MEDECIN}, certifie... [À COMPLÉTER : durée]\r\n"   # fermeture oubliée
    "[IMAGERIE]\r\nRADIOGRAPHIE\r\nSOUS-CATÉGORIE : Radiographie\r\nTITRE : Radiographie du poignet gauche\r\n"
    "A faire pratiquer en cabinet de radiologie.\r\n[FIN_IMAGERIE]\r\n"
)


def test_liste_et_ordre():
    docs = ex.lister_documents(SYNTHESE, DOCS)
    assert [(d.groupe, d.menu) for d in docs] == [
        ("Consultation", "Consultation — Toux"),
        ("Courriers", "Cardiologie"),
        ("Courriers", "Pneumologie"),
        ("Courriers", "Psychologue (Mon soutien psy)"),
        ("Ordonnances", "Imagerie — Radiographie du poignet gauche"),
        ("Ordonnances", "Kiné — Rééducation lombaire"),
        ("Certificats", "EPS — inaptitude"),
    ]
    assert docs[1].libelle == "Courrier — Cardiologie"


def par_balise(balise):
    return next(d for d in ex.lister_documents(SYNTHESE, DOCS) if d.balise == balise)


def test_ligne_repere_et_titre_non_colles():
    assert par_balise("COURRIER").texte == "Chère Consœur,\r\nqui présente une dyspnée.\r\n{MEDECIN}"
    assert par_balise("KINE").texte == ("A faire pratiquer par masseur kinésithérapeute :\r\n"
                                        "- Rééducation d'une affection du rachis lombo-sacré")
    assert par_balise("IMAGERIE").texte == "A faire pratiquer en cabinet de radiologie."


def test_consultation_collee_en_un_seul_bloc():
    t = par_balise("OBSERVATION").texte
    assert t.startswith("Toux\r\n- Toux **sèche**") and "Examen:" in t and t.endswith("surveillance")


def test_aucun_document_fourni_ne_change_de_champ():
    assert not any(d.get("etapes") for d in DOCS)


def test_homonymes_numerotes_et_noms_longs():
    t = "".join(f"[COURRIER]\n{r}\nTexte\n[FIN_COURRIER]\n" for r in ("ORL", "ORL", "Avis " + "long " * 30))
    menus = [d.menu for d in ex.lister_documents(t, DOCS)]
    assert menus[:2] == ["ORL 1/3", "ORL 2/3"]
    assert len(menus[2]) <= 50 and menus[2].endswith("…")


def test_documents_reunis_par_rubrique():
    """Paramétrage personnel sans rubrique ou en désordre."""
    defs = [{"balise": "A", "groupe": "X"}, {"balise": "B"}, {"balise": "C", "groupe": "X"}]
    docs = ex.lister_documents("[A]\na\n[B]\nb\n[C]\nc\n", defs)
    assert [(d.balise, d.groupe) for d in docs] == [("A", "X"), ("C", "X"), ("B", ex.AUTRES)]
    assert ex.lister_documents("[B]\nb\n", [{"balise": "B"}])[0].groupe == ""


def test_fermeture_oubliee():
    assert par_balise("CERTIFICAT").texte == "Je soussigné {MEDECIN}, certifie... [À COMPLÉTER : durée]"


def test_macro_medecin():
    assert ex.remplacer_macros("Signé {MEDECIN} et {{MEDECIN}}", "Docteur DUPONT Jean") == \
        "Signé Docteur DUPONT Jean et Docteur DUPONT Jean"
    assert ex.remplacer_macros("{MEDECIN}", r"A\1") == r"A\1"
    assert ex.remplacer_macros("{MEDECIN}", "") == "[À COMPLÉTER : nom du médecin]"


def test_certificat_violences():
    t = ("Je soussigné {MEDECIN}, docteur en médecine, certifie avoir examiné le 10/12/2026 à [À COMPLÉTER], à Reims\n"
         "Constatations médicales\n- [À COMPLÉTER]\nConclusion\n[ITT À DÉTERMINER PAR LE MÉDECIN]")
    m = ex.elements_a_completer(t)
    assert any("ITT" in x for x in m) and any("Heure" in x for x in m) and any("constatation" in x for x in m)


def test_rien():
    assert ex.lister_documents("texte sans balise", DOCS) == []
    assert ex.lister_documents("", DOCS) == []


def test_balise_dans_le_texte_ignoree():
    t = "[KINE]\r\nTITRE : Zone\r\nVoir aussi [COURRIER] plus tard\r\n[FIN_KINE]"
    docs = ex.lister_documents(t, DOCS)
    assert len(docs) == 1 and "Voir aussi [COURRIER] plus tard" in docs[0].texte


def test_mise_en_forme():
    assert ex.preparer_collage("**Gras** <u>sous</u> *ital* # Titre {{NomPatient}}") == "Gras sous ital # Titre {NomPatient}"
    assert ex.preparer_collage("# Titre\nligne") == "Titre\nligne"
    assert ex.preparer_collage("**Gras**", garder_mise_en_forme=True) == "**Gras**"
    assert ex.preparer_collage("snake_case_name a*b") == "snake_case_name a*b"


def test_elements_a_completer():
    m = ex.elements_a_completer(par_balise("CERTIFICAT").texte)
    assert len(m) == 1 and m[0].startswith("durée manquant(e)")
    assert ex.elements_a_completer(par_balise("COURRIER").texte) == []


def test_filtrer_prompt():
    p = "A\n#@ETIQUETTE_DEBUT\nE\n#@ETIQUETTE_FIN\nB"
    assert ex.filtrer_prompt(p, {}) == "A\nB"
    assert ex.filtrer_prompt(p, {"etiquette": True}) == "A\nE\nB"


def test_prompt_fourni_coherent_avec_parametrage():
    """Chaque balise du paramétrage figure dans le prompt (ouverture et fermeture),
    et le prompt garde les règles de Dr Santé outils voulues."""
    prompt = (Path(__file__).parent.parent / "medpasteur" / "donnees" / "prompt_heidi.txt").read_text(encoding="utf-8")
    assert "NE JAMAIS INVENTER" in prompt
    for d in DOCS:
        assert f"[{d['balise']}]" in prompt and f"[FIN_{d['balise']}]" in prompt, d["balise"]
    trouvees = {d.balise for d in ex.lister_documents(prompt, DOCS)}
    assert trouvees == {d["balise"] for d in DOCS}
    for regle in ("NGAP titre XIV", "NGAP titre XVI", "jamais de bilan, prise de sang", "{MEDECIN}"):
        assert regle in prompt, regle
    for interdit in ("Dr Santé", "[DRSANTE]", "{AuteurNomLong}", "{NomPrenomPatient}", "[BIOLOGIE]"):
        assert interdit not in prompt, interdit
