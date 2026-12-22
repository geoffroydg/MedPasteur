# Contexte pour Claude Code

MedPasteur : logiciel générique Windows + Mac (Python, tkinter, pynput) qui copie un prompt Heidi à balises et colle, via un menu (Ctrl+Alt+H / Maj+clic molette), les documents balisés dans n'importe quel logiciel. Indépendant de `geoffroydg/drsante-outils` (outil Dr Santé, ne pas le modifier depuis ici).

## Règles impératives

- **Aucune donnée patient** dans le dépôt (exemples fictifs seulement).
- Prompt : toujours garder « NE JAMAIS INVENTER » ; rien d'ajouté qui n'a pas été dit.
- `prompt_heidi.txt` est produit à partir du prompt de `drsante-outils` par `adaptation.json` : une consigne propre à MedPasteur va dans `adaptation.json` (sinon écrasée par la mise à jour automatique).
- Une balise se modifie dans `medpasteur/donnees/prompt_heidi.txt` ET `medpasteur/donnees/parametrage.json` (test `test_prompt_fourni_coherent_avec_parametrage`).
- `extraction.py` et `parametrage.py` restent purs (sans pynput/tkinter) : testés sous Linux.
- Pas de pousse directe sur `main` : branche + PR.

## Style

Réponses courtes, en français. Utilisateur débutant : texte exact à copier-coller et geste précis.
