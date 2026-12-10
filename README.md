# MedPasteur

Petit logiciel **Windows et Mac** qui fait le lien entre **Heidi** (transcription de consultation) et **n'importe quel logiciel médical** (ou traitement de texte, messagerie sécurisée...).

1. **Copier le prompt Heidi** : un modèle de prompt qui fait rédiger à Heidi chaque document entre deux balises (`[COURRIER]…[FIN_COURRIER]`, `[ORDONNANCE]`, `[CERTIFICAT]`...), avec la règle absolue « ne jamais inventer ».
2. **Menu de collage** : après avoir copié la synthèse Heidi, **Ctrl+Alt+H** (ou **Maj+clic molette**) ouvre un menu sous la souris avec tous les documents trouvés. Un clic colle le document choisi à l'endroit du curseur. Les documents déjà collés sont cochés ; la synthèse complète reste dans le presse-papiers pour coller le suivant.

Logiciel indépendant de **Dr Santé outils** (qui reste l'outil dédié à Dr Santé). Les deux peuvent tourner ensemble : dans Dr Santé, Maj+clic molette reste à Dr Santé outils (`applications_ignorees`).

## Installer

**Windows** : télécharger `MedPasteur-Windows.zip` (onglet *Releases* du dépôt), le décompresser, double-cliquer sur `MedPasteur.exe`. Si Windows affiche « Windows a protégé votre ordinateur » : **Informations complémentaires** → **Exécuter quand même**. Si votre logiciel médical tourne en mode administrateur, lancez MedPasteur de la même façon (clic droit → *Exécuter en tant qu'administrateur*).

**Mac** : télécharger `MedPasteur-Mac.zip`, double-cliquer pour le décompresser, glisser `MedPasteur` dans *Applications*. Premier lancement : **clic droit → Ouvrir → Ouvrir** (application non signée). Puis, une seule fois : *Réglages Système → Confidentialité et sécurité → Accessibilité* : activer « MedPasteur », et pareil dans *Surveillance de l'entrée*. Quitter et relancer.

## Au quotidien

1. Une fois : bouton **Copier le prompt Heidi**, puis dans Heidi : votre modèle → tout sélectionner → coller → enregistrer.
2. Après chaque consultation : copier la synthèse Heidi, cliquer dans votre logiciel à l'endroit voulu, **Ctrl+Alt+H** (ou **Maj+clic molette**), choisir le document.
3. Une mention `[À COMPLÉTER : …]` (élément obligatoire non dit en consultation) déclenche une alerte après le collage.

## Paramétrer (sans programmer)

Bouton **Ouvrir le dossier des réglages**, puis modifier `parametrage.json` (bouton **Recharger le paramétrage** ensuite) :

- `raccourcis` : `menu_clavier` (ex. `Ctrl+Alt+H`, `Cmd+Maj+V`, `F9`) et `menu_souris` (ex. `Maj+Clic molette`, `Ctrl+Bouton latéral 1` ; boutons latéraux sur Windows seulement). Laisser `""` pour désactiver.
- `documents` : la liste des balises reconnues, dans l'ordre du menu. `libelle` = nom dans le menu ; `ligne_repere: true` = la 1re ligne du document (ex. CARDIOLOGIE) s'affiche dans le menu et n'est pas collée. **Nouveau document = une ligne ici + le même modèle dans le prompt.**
- `etapes` (facultatif, par document) : remplir plusieurs champs, ex. `[{"coller": "$texte"}, {"touche": "Tab", "fois": 3}, {"coller": "Texte fixe"}]`.
- `collage_automatique` : `false` = le document est seulement copié (vous collez vous-même).
- `garder_mise_en_forme` : `true` = garder `**gras**` (logiciels qui l'interprètent).
- `applications_autorisees` : si la liste n'est pas vide, collage automatique seulement dans ces logiciels (ex. `["Weda.exe"]`), copie simple ailleurs.
- `applications_ignorees` : logiciels où le raccourci souris ne fait rien.

**Votre propre prompt** : placer un fichier `prompt_heidi.txt` dans le dossier des réglages : il remplace celui fourni. Blocs facultatifs : `#@NOM_DEBUT` … `#@NOM_FIN`, gardés si `"options_prompt": {"nom": true}`.

## Sécurité et confidentialité

- Rien n'est enregistré ni envoyé sur internet : le logiciel lit le presse-papiers et colle, c'est tout.
- Le collage s'arrête si une autre fenêtre passe au premier plan (jamais de données patient collées au mauvais endroit).
- Textes copiés exclus de l'historique du presse-papiers (Windows : Win+V et cloud ; Mac : marqués confidentiels).
- Aucune donnée patient dans ce dépôt (exemples des tests fictifs).

## Développement

Python 3.12 (`tkinter`, `pynput`, `pyperclip`, `pyobjc` sur Mac). `python lancer.py` pour lancer, `python -m pytest` pour les tests. Fabrication Windows/Mac : `.github/workflows/fabrication.yml`.

---
Conçu par le Dr Geoffroy Dagher.
