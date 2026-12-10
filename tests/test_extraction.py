"""Tests sur une synthèse FICTIVE : aucune donnée patient."""
import json
from pathlib import Path

from medpasteur import extraction as ex

DOCS = json.loads((Path(__file__).parent.parent / "medpasteur" / "donnees" / "parametrage.json")
                  .read_text(encoding="utf-8"))["documents"]

SYNTHESE = (
    "Préambule libre\r\n"
    "[OBSERVATION]\r\nMotif : **toux**\r\nExamen : normal\r\n[FIN_OBSERVATION]\r\n---DOC---\r\n"
    "[COURRIER]\r\nCARDIOLOGIE\r\nChère Consœur,\r\nqui présente une dyspnée.\r\n[FIN_COURRIER]\r\n---DOC---\r\n"
    "**[COURRIER]**\r\nPNEUMOLOGIE\r\nTexte 2\r\n[FIN_COURRIER]\r\n---DOC---\r\n"
    "[KINE]\r\nRééducation lombaire\r\n[À COMPLÉTER : nombre de séances]\r\n[FIN_KINE]\r\n---DOC---\r\n"
    "[CERTIFICAT]\r\nSPORT — ABSENCE DE CONTRE-INDICATION\r\nTexte du certificat\r\n"   # fermeture oubliée
    "[ARRET]\r\nLombalgie aiguë\r\n[FIN_ARRET]\r\n"
)


def test_liste_et_ordre():
    docs = ex.lister_documents(SYNTHESE, DOCS)
    assert [d.libelle for d in docs] == [
        "Observation de consultation — Motif : toux",
        "Courrier 1/2 — CARDIOLOGIE",
        "Courrier 2/2 — PNEUMOLOGIE",
        "Kinésithérapie — Rééducation lombaire",
        "Certificat — SPORT — ABSENCE DE CONTRE-INDICATION",
        "Arrêt de travail (motif) — Lombalgie aiguë",
    ]


def test_ligne_repere_non_collee():
    docs = ex.lister_documents(SYNTHESE, DOCS)
    assert docs[1].texte == "Chère Consœur,\r\nqui présente une dyspnée."
    assert docs[0].texte.startswith("Motif : **toux**")   # pas de ligne repère pour l'observation


def test_fermeture_oubliee():
    docs = ex.lister_documents(SYNTHESE, DOCS)
    assert docs[4].texte == "Texte du certificat"


def test_rien():
    assert ex.lister_documents("texte sans balise", DOCS) == []
    assert ex.lister_documents("", DOCS) == []


def test_balise_dans_le_texte_ignoree():
    t = "[KINE]\r\nZone\r\nVoir aussi [COURRIER] plus tard\r\n[FIN_KINE]"
    docs = ex.lister_documents(t, DOCS)
    assert len(docs) == 1 and "Voir aussi [COURRIER] plus tard" in docs[0].texte


def test_mise_en_forme():
    assert ex.preparer_collage("**Gras** <u>sous</u> *ital* # Titre {{NomPatient}}") == "Gras sous ital # Titre {NomPatient}"
    assert ex.preparer_collage("# Titre\nligne") == "Titre\nligne"
    assert ex.preparer_collage("**Gras**", garder_mise_en_forme=True) == "**Gras**"
    assert ex.preparer_collage("snake_case_name a*b") == "snake_case_name a*b"


def test_elements_a_completer():
    docs = ex.lister_documents(SYNTHESE, DOCS)
    m = ex.elements_a_completer(docs[3].texte)
    assert len(m) == 1 and m[0].startswith("nombre de séances")
    assert ex.elements_a_completer(docs[1].texte) == []


def test_filtrer_prompt():
    p = "A\n#@ETIQUETTE_DEBUT\nE\n#@ETIQUETTE_FIN\nB"
    assert ex.filtrer_prompt(p, {}) == "A\nB"
    assert ex.filtrer_prompt(p, {"etiquette": True}) == "A\nE\nB"


def test_prompt_fourni_coherent_avec_parametrage():
    """Chaque balise du paramétrage figure dans le prompt (ouverture et fermeture)."""
    prompt = (Path(__file__).parent.parent / "medpasteur" / "donnees" / "prompt_heidi.txt").read_text(encoding="utf-8")
    assert "NE JAMAIS INVENTER" in prompt
    for d in DOCS:
        assert f"[{d['balise']}]" in prompt and f"[FIN_{d['balise']}]" in prompt, d["balise"]
    # Le modèle du prompt lui-même est bien découpé par le logiciel
    assert len(ex.lister_documents(prompt, DOCS)) == len(DOCS)
