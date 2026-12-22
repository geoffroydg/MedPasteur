"""Prompt MedPasteur = prompt Heidi de Dr Santé outils + règles d'adaptation
(donnees/adaptation.json). Code pur : testé par tests/test_adaptation.py."""
from __future__ import annotations

import re

__all__ = ["ErreurAdaptation", "adapter", "verifier", "balises_du_prompt", "ajouter_consignes"]


class ErreurAdaptation(ValueError):
    pass


def _normaliser(t: str) -> str:
    return (t or "").lstrip("\ufeff").replace("\r\n", "\n").rstrip() + "\n"


def adapter(source: str, adaptation: dict) -> str:
    """Applique les règles, dans l'ordre. Un repère obligatoire introuvable
    (Dr Santé outils réorganisé) lève ErreurAdaptation : rien n'est mis à jour."""
    t = _normaliser(source)
    try:
        for r in adaptation["regles"]:
            if "cherche" in r:
                debut = t.find(r["cherche"])
                if debut >= 0:
                    t = t.replace(r["cherche"], r["par"])
                    continue
            else:
                debut = t.find(r["de"])
                fin = t.find(r["jusqua"], debut + len(r["de"])) if debut >= 0 else -1
                if fin >= 0:
                    t = t[:debut] + r["par"] + t[fin:]
                    continue
            if not r.get("facultatif"):
                raise ErreurAdaptation(f"repère introuvable : « {r.get('cherche') or r.get('de')} »".replace("\n", " "))
        ajouts = adaptation.get("ajouts") or []
        return ajouter_consignes(t, "\n".join(ajouts))
    except (KeyError, TypeError) as e:
        raise ErreurAdaptation(f"règles d'adaptation invalides : {e}") from e


def ajouter_consignes(prompt: str, consignes: str) -> str:
    consignes = "\n".join(l for l in (consignes or "").splitlines() if not l.lstrip().startswith("#")).strip()
    if not consignes:
        return _normaliser(prompt)
    return _normaliser(prompt) + "\n(CONSIGNES COMPLÉMENTAIRES — sans jamais déroger à « ne jamais inventer »)\n" + consignes + "\n"


def balises_du_prompt(prompt: str) -> list[str]:
    """Balises de documents définies par des modèles [X] … [FIN_X]."""
    fins = re.findall(r"^\[FIN_([A-Z0-9_]+)\]\s*$", prompt, re.M)
    return list(dict.fromkeys(b for b in fins if re.search(rf"^\[{b}\]\s*$", prompt, re.M)))


def verifier(prompt: str, balises: list[str]) -> None:
    """Garde-fous avant d'accepter un prompt mis à jour."""
    if "ne jamais inventer" not in prompt.lower():
        raise ErreurAdaptation("règle « NE JAMAIS INVENTER » absente")
    reste = re.search(r"DR ?SANT[ÉE]|ETIQUETTE|\{(?!MEDECIN\})[A-Za-z_]+\}", prompt, re.I)
    if reste:
        raise ErreurAdaptation(f"élément propre à Dr Santé non adapté : « {reste.group(0)} »")
    presentes = set(balises_du_prompt(prompt))
    manquantes = [b for b in balises if b not in presentes]
    if manquantes:
        raise ErreurAdaptation("balises disparues : " + ", ".join(manquantes))
