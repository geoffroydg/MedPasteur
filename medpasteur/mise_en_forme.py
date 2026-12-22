"""Texte balisé (Markdown de la synthèse) -> HTML et RTF, pour le collage sur Mac.

Code pur (aucune dépendance système) : testé par tests/test_mise_en_forme.py.
Reconnu : **gras**, __gras__, *italique*, _italique_, <u>souligné</u>, et le
drapeau rouge <u>**texte**</u> (gras, souligné, rouge).

Le texte visible est toujours celui d'extraction.nettoyer_mise_en_forme : les
mêmes suppressions sont faites ici, dans le même ordre, en notant au passage le
style de chaque caractère. Un marqueur non fermé ne fait donc jamais perdre de texte.
"""
from __future__ import annotations

import html
import re

__all__ = ["mode_riche", "en_html", "en_rtf"]

_ROUGE = "#c00000"


def mode_riche(reglage: str, mac: bool) -> bool:
    """"texte" : jamais de mise en forme ; "auto" (défaut) et "riche" : sur Mac seulement."""
    return bool(mac) and reglage != "texte"


def _styler(styles: list, debut: int, fin: int, *noms: str) -> None:
    for i in range(debut, fin):
        styles[i] = styles[i].union(noms)


def _retirer(texte: str, styles: list, zones) -> tuple[str, list]:
    """Supprime les zones (début, fin) du texte et de la liste des styles."""
    garde = [True] * len(texte)
    for debut, fin in zones:
        garde[debut:fin] = [False] * (fin - debut)
    return ("".join(c for c, g in zip(texte, garde) if g),
            [s for s, g in zip(styles, garde) if g])


def _analyser(t: str) -> tuple[str, list]:
    """Texte visible et, pour chaque caractère, l'ensemble de ses styles."""
    styles = [frozenset()] * len(t)

    for m in re.finditer(r"<u>\*\*(?:(?!</u>)[^\r\n])+?\*\*</u>", t):
        _styler(styles, m.start(), m.end(), "b", "u", "rouge")

    # Balises HTML : style seulement entre une ouverture et sa fermeture, sur une même ligne
    noms = {"u": "u", "b": "b", "strong": "b", "i": "i", "em": "i"}
    balises = list(re.finditer(r"<(/?)(u|b|i|em|strong|span|mark)\b[^>]*>", t, re.I))
    ouvertes: list = []
    for m in balises:
        nom = m.group(2).lower()
        if not m.group(1):
            ouvertes.append((nom, m.end()))
            continue
        for k in range(len(ouvertes) - 1, -1, -1):
            if ouvertes[k][0] == nom:
                debut = ouvertes.pop(k)[1]
                if nom in noms and not re.search(r"[\r\n]", t[debut:m.start()]):
                    _styler(styles, debut, m.start(), noms[nom])
                break
    t, styles = _retirer(t, styles, [m.span() for m in balises])

    # Gras : repérage des paires, puis suppression de tous les ** et __
    for motif in (r"\*\*(?=\S)([^\r\n]+?)(?<=\S)\*\*", r"(?<!\w)__(?=\S)([^\r\n]+?)(?<=\S)__(?!\w)"):
        for m in re.finditer(motif, t):
            _styler(styles, m.start(1), m.end(1), "b")
    for marque in (r"\*\*", "__"):
        t, styles = _retirer(t, styles, [m.span() for m in re.finditer(marque, t)])

    # Italique
    for motif in (r"(?<![\w*])\*(?=\S)([^*\r\n]+?)(?<=\S)\*(?![\w*])",
                  r"(?<![\w_])_(?=\S)([^_\r\n]+?)(?<=\S)_(?![\w_])"):
        zones = []
        for m in re.finditer(motif, t):
            _styler(styles, m.start(1), m.end(1), "i")
            zones += [(m.start(), m.start(1)), (m.end(1), m.end())]
        t, styles = _retirer(t, styles, zones)

    # Titres Markdown : le « # » disparaît
    titres = re.finditer(r"^[ \t]*#{1,6}[ \t]+", t, flags=re.M)
    return _retirer(t, styles, [m.span() for m in titres])


def _lignes(texte: str) -> list[list[tuple[str, frozenset]]]:
    """Par ligne, la suite des morceaux (texte, styles identiques)."""
    t, styles = _analyser(texte or "")
    lignes: list = [[]]
    i = 0
    while i < len(t):
        if t[i] in "\r\n":
            i += 2 if t[i:i + 2] == "\r\n" else 1
            lignes.append([])
            continue
        j = i + 1
        while j < len(t) and t[j] not in "\r\n" and styles[j] == styles[i]:
            j += 1
        lignes[-1].append((t[i:j], styles[i]))
        i = j
    return lignes


def _html_morceau(texte: str, styles: frozenset) -> str:
    h = html.escape(texte).encode("ascii", "xmlcharrefreplace").decode("ascii")
    for s in ("u", "i", "b"):
        if s in styles:
            h = f"<{s}>{h}</{s}>"
    if "rouge" in styles:
        h = f'<span style="color:{_ROUGE}">{h}</span>'
    return h


def en_html(texte: str) -> str:
    """Fragment HTML sans police ni taille ; pre-wrap garde les espaces et tabulations."""
    corps = "<br>".join("".join(_html_morceau(*m) for m in ligne) for ligne in _lignes(texte))
    return f'<meta charset="utf-8"><div style="white-space:pre-wrap">{corps}</div>'


def _rtf_car(c: str) -> str:
    if c in "\\{}":
        return "\\" + c
    if c == "\t":
        return "\\tab "
    if " " <= c <= "~":
        return c
    # \uN : entiers 16 bits signés (deux pour les caractères hors BMP), « ? » en repli
    o = c.encode("utf-16-le", "surrogatepass")
    return "".join(f"\\u{int.from_bytes(o[i:i + 2], 'little', signed=True)}?"
                   for i in range(0, len(o), 2))


def _rtf_morceau(texte: str, styles: frozenset) -> str:
    r = "".join(map(_rtf_car, texte))
    codes = "".join(code for s, code in (("b", "\\b"), ("i", "\\i"), ("u", "\\ul"), ("rouge", "\\cf1"))
                    if s in styles)
    return f"{{{codes} {r}}}" if codes else r


def en_rtf(texte: str) -> str:
    """RTF en ASCII pur, sans table de polices ni taille."""
    corps = "\\par\n".join("".join(_rtf_morceau(*m) for m in ligne) for ligne in _lignes(texte))
    rouge = "".join(f"\\{n}{int(_ROUGE[i:i + 2], 16)}" for n, i in (("red", 1), ("green", 3), ("blue", 5)))
    return f"{{\\rtf1\\ansi\\ansicpg1252\\uc1{{\\colortbl;{rouge};}}\n{corps}}}"
