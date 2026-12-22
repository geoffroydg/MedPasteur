import json
from pathlib import Path

import pytest

from medpasteur import adaptation, maj_prompt

DONNEES = Path(__file__).parent.parent / "medpasteur" / "donnees"
REGLES = json.loads((DONNEES / "adaptation.json").read_text(encoding="utf-8"))
PROMPT = (DONNEES / "prompt_heidi.txt").read_text(encoding="utf-8")
BALISES = [d["balise"] for d in json.loads((DONNEES / "parametrage.json").read_text(encoding="utf-8"))["documents"]]

# Mini prompt fictif reprenant les repères de Dr Santé outils
SOURCE = """(Source unique : transcript.)
(BALISES DES DOCUMENTS — pour l'automatisation de collage)
Chaque document généré est encadré par sa paire de balises.
(MACROS DR SANTÉ — remplacées)
{AuteurNomLong}
(RÈGLE DES ÉLÉMENTS OBLIGATOIRES)
Produire uniquement : (A) les blocs.

(A) BLOCS CLINIQUES — MOTIFS
FORMAT STRICT PAR MOTIF :
(BLOC TECHNIQUE DRSANTÉ — OBLIGATOIRE)
[DRSANTE]
[FIN_DRSANTE]
(B) DOCUMENTS
Juste après "Chère Consœur, Cher Confrère," : aucune phrase.
[COURRIER]
qui présente [motif].
{AuteurNomLong} {NomPrenomPatient} {DateNaissancePatient}
[FIN_COURRIER]
"""


def test_adaptation():
    p = adaptation.adapter("\ufeff" + SOURCE.replace("\n", "\r\n"), REGLES)
    adaptation.verifier(p, ["OBSERVATION", "COURRIER"])
    assert "Je vous adresse [identité" in p and "{MEDECIN} [NOM Prénom du patient]" in p


def test_structure_changee_refusee():
    with pytest.raises(adaptation.ErreurAdaptation, match="repère introuvable"):
        adaptation.adapter(SOURCE.replace("(BLOC TECHNIQUE", "(AUTRE"), REGLES)


@pytest.mark.parametrize("prompt", [
    PROMPT.replace("NE JAMAIS INVENTER", "").replace("Ne jamais inventer", "").replace("ne jamais inventer", ""),
    PROMPT + "\n{NouvelleMacro}",
    PROMPT.replace("[FIN_KINE]\n", "\n"),
])
def test_garde_fous(prompt):
    with pytest.raises(adaptation.ErreurAdaptation):
        adaptation.verifier(prompt, BALISES)


def test_prompt_fourni_verifie():
    adaptation.verifier(PROMPT, BALISES)


def test_consignes():
    assert adaptation.ajouter_consignes("A\n", "# aide\n") == "A\n"
    assert adaptation.ajouter_consignes("A\n", "# aide\nTutoyer").endswith("Tutoyer\n")


def test_synchroniser_et_echec_conserve_l_ancien(tmp_path):
    def lire(url):
        if url == maj_prompt.URL_PROMPT:
            return SOURCE
        raise OSError("404")  # dépôt MedPasteur privé : règles livrées

    maj_prompt.synchroniser(["COURRIER"], lire, tmp_path)
    avant = (tmp_path / maj_prompt.CACHE).read_text(encoding="utf-8")
    with pytest.raises(adaptation.ErreurAdaptation):
        maj_prompt.synchroniser(["COURRIER"], lambda url: "page d'erreur", tmp_path)
    assert (tmp_path / maj_prompt.CACHE).read_text(encoding="utf-8") == avant
