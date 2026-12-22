"""Mémoire de la dernière synthèse (sécurité : jamais le patient précédent). Textes fictifs."""
import pytest

from medpasteur.extraction import Memoire, motif_principal

DEFS = [{"balise": "OBSERVATION", "libelle": "Consultation"}, {"balise": "COURRIER", "libelle": "Courrier"}]
S1 = "[OBSERVATION]\nToux\n[FIN_OBSERVATION]\n[COURRIER]\nLettre 1\n[FIN_COURRIER]"
S2 = "[OBSERVATION]\nEntorse\n[FIN_OBSERVATION]"


class Horloge:
    t = 1000.0

    def __call__(self):
        return self.t


@pytest.fixture
def h():
    return Horloge()


def test_reprise_apres_un_collage(h):
    m = Memoire(15, h)
    docs, de_memoire = m.documents(S1, DEFS)
    assert len(docs) == 2 and not de_memoire and motif_principal(docs) == "Toux"
    m.dernier_copie = "Lettre 1"
    m.marquer_colle(S1, 1)
    docs, de_memoire = m.documents("Lettre 1\r\n", DEFS)
    assert len(docs) == 2 and de_memoire and m.colles == {1}
    assert not m.autre_texte("Lettre 1\r\n") and m.autre_texte("Autre patient") and not m.autre_texte("")


def test_expire_et_ouvrir_le_menu_ne_prolonge_pas(h):
    m = Memoire(15, h)
    m.documents(S1, DEFS)
    h.t += 14 * 60
    assert m.documents("", DEFS)[1]
    h.t += 60
    assert m.documents("", DEFS) == ([], False)
    assert m.expiree and m.texte == "" and m.dernier_copie == ""


def test_coller_prolonge(h):
    m = Memoire(15, h)
    m.documents(S1, DEFS)
    h.t += 14 * 60
    m.marquer_colle(S1, 0)
    h.t += 14 * 60
    assert m.documents("", DEFS)[1]


def test_nouvelle_synthese_remplace_et_decoche(h):
    m = Memoire(15, h)
    m.documents(S1, DEFS)
    m.marquer_colle(S1, 0)
    docs, de_memoire = m.documents(S2, DEFS)
    assert motif_principal(docs) == "Entorse" and not de_memoire and m.colles == set()


def test_oublier(h):
    m = Memoire(15, h)
    m.documents(S1, DEFS)
    m.dernier_copie = "Lettre 1"
    assert m.est_a_nous(S1) and m.est_a_nous("Lettre 1") and not m.est_a_nous("autre") and not m.est_a_nous("")
    m.oublier()
    assert m.documents("Lettre 1", DEFS) == ([], False) and not m.expiree
    assert m.est_a_nous("Lettre 1\r\n") and m.est_a_nous(S1)  # encore reconnus pour vider le presse-papiers


@pytest.mark.parametrize("reglage, minutes", [(5, 5), ("20", 20), ("abc", 15), (None, 15), (-3, 0), ("nan", 15), ("inf", 15)])
def test_duree_reglable(reglage, minutes):
    assert Memoire(reglage).minutes == minutes


def test_duree_zero_ne_garde_rien(h):
    m = Memoire(0, h)
    assert m.documents(S1, DEFS)[0]
    assert m.documents("Lettre 1", DEFS) == ([], False)


def test_horloge_reculee_efface_par_prudence(h):
    m = Memoire(15, h)
    m.documents(S1, DEFS)
    h.t -= 3600
    assert m.documents("", DEFS) == ([], False)
