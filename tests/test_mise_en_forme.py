"""Mise en forme riche (Mac) : HTML et RTF. Exemples fictifs."""
import re
from html.parser import HTMLParser

import pytest

from medpasteur import extraction as ex
from medpasteur import mise_en_forme as mf


class _Html(HTMLParser):
    """Texte visible + styles actifs de chaque caractère."""

    def __init__(self):
        super().__init__()
        self.car, self.pile = [], []

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self.car.append(("\n", frozenset()))
        elif tag in ("b", "i", "u"):
            self.pile.append(tag)
        elif tag == "span":
            self.pile.append("rouge")

    def handle_endtag(self, tag):
        nom = "rouge" if tag == "span" else tag
        if nom in self.pile:
            del self.pile[len(self.pile) - 1 - self.pile[::-1].index(nom)]

    def handle_data(self, d):
        self.car += [(c, frozenset(self.pile)) for c in d]


def lire_html(h):
    p = _Html()
    p.feed(h)
    p.close()
    return p.car


def lire_rtf(r):
    """Mini-lecteur du RTF produit par le module."""
    assert r.startswith("{\\rtf1") and r.endswith("}") and r.isascii()
    corps = re.sub(r"\{\\colortbl[^}]*\}", "", r[1:-1])
    motif = re.compile(r"\\u(-?\d+)\?|\\([\\{}])|\\([a-z]+)(-?\d+)? ?|([{}])|([\r\n])|(.)")
    car, pile, etat = [], [], frozenset()
    for u, echap, mot, n, accolade, saut, brut in motif.findall(corps):
        if u:
            car.append((chr(int(u) % 65536), etat))
        elif echap or brut:
            car.append((echap or brut, etat))
        elif mot in ("par", "tab"):
            car.append(("\n" if mot == "par" else "\t", etat))
        elif mot in ("b", "i"):
            etat |= {mot}
        elif mot == "ul":
            etat |= {"u"}
        elif mot == "cf":
            etat |= {"rouge"}
        elif accolade == "{":
            pile.append(etat)
        elif accolade == "}":
            etat = pile.pop()
    assert not pile
    texte = "".join(c for c, _ in car).encode("utf-16", "surrogatepass").decode("utf-16")
    styles = [s for c, s in car if not 0xDC00 <= ord(c) <= 0xDFFF]
    return list(zip(texte, styles))


LECTEURS = [(mf.en_html, lire_html), (mf.en_rtf, lire_rtf)]

EXEMPLES = [
    "",
    "Texte simple",
    "Anamnèse : œdème, SpO₂ 97 % → stable\n\n\nExamen  clinique\n",
    "**Conclusion** : angine *virale* probable",
    "Drapeau : <u>**douleur thoracique**</u> à surveiller",
    "Chemin C:\\temp {x} <5 & >3 \"ok\" &amp; 😀 𝔸",
    "**gras non fermé\nsuite ** isolé *",
    "<u>souligné non fermé </b> fin",
    "# Titre\n## Sous-titre\n- puce\n* puce * étoile",
    "***très*** __fort__ _penché_ nom_de_fichier 2*3*4",
    "ligne\r\nligne\r\n\r\n\tretrait   espaces  ",
    "**a\nb** <u>c\nd</u> <span style='x'>e</span> <mark>f</mark>",
]


@pytest.mark.parametrize("rendre,lire", LECTEURS)
@pytest.mark.parametrize("texte", EXEMPLES)
def test_texte_visible_identique_au_texte_brut(rendre, lire, texte):
    attendu = re.sub(r"\r\n?", "\n", ex.nettoyer_mise_en_forme(texte))
    assert "".join(c for c, _ in lire(rendre(texte))) == attendu


def styles(car, mot):
    t = "".join(c for c, _ in car)
    i = t.index(mot)
    s = {car[j][1] for j in range(i, i + len(mot))}
    assert len(s) == 1, s
    return set(s.pop())


@pytest.mark.parametrize("rendre,lire", LECTEURS)
def test_styles(rendre, lire):
    car = lire(rendre("un **gras** et *penché*, <u>trait</u>, <u>**alerte**</u>, ***deux***, fin"))
    assert styles(car, "un ") == set()
    assert styles(car, "gras") == {"b"}
    assert styles(car, "penché") == {"i"}
    assert styles(car, "trait") == {"u"}
    assert styles(car, "alerte") == {"b", "u", "rouge"}
    assert styles(car, "deux") == {"b", "i"}
    assert styles(car, "fin") == set()


@pytest.mark.parametrize("rendre,lire", LECTEURS)
def test_marqueurs_desequilibres_sans_style(rendre, lire):
    car = lire(rendre("**ouvert\n<u>seul\nfin** ici"))
    assert all(not s for _, s in car)


def test_pas_de_police_ni_de_taille_imposee():
    assert "\\fs" not in mf.en_rtf("x") and "\\fonttbl" not in mf.en_rtf("x")
    assert "font" not in mf.en_html("x")


@pytest.mark.parametrize("reglage,mac,attendu", [
    ("auto", True, True), ("auto", False, False), (None, True, True), ("???", True, True),
    ("???", False, False), ("texte", True, False), ("texte", False, False),
    ("riche", True, True), ("riche", False, False),
])
def test_mode_riche(reglage, mac, attendu):
    assert mf.mode_riche(reglage, mac) is attendu
