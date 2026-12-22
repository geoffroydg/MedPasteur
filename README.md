# MedPasteur

Petit logiciel **Windows et Mac** qui fait le lien entre **Heidi** (transcription de consultation) et **n'importe quel logiciel médical** (ou traitement de texte, messagerie sécurisée...).

1. **Copier le prompt Heidi** : le prompt de Dr Santé outils, adapté à tout logiciel. Heidi rédige un bloc **Observation** (anamnèse, examen, diagnostic, synthèse, motif par motif) puis chaque document entre deux balises : courriers, kiné, soins infirmiers, orthophonie, orthoptie, podologie, matériel, activité physique adaptée, psychologue, certificats, imagerie. Mêmes règles que Dr Santé outils (NGAP kiné et infirmier, certificats, jamais de biologie ni de médicaments), avec la règle absolue « ne jamais inventer ».
2. **Menu de collage** : après avoir copié la synthèse Heidi, **Ctrl+Alt+H** (ou **Maj+clic molette**) ouvre un menu sous la souris avec tous les documents trouvés. Un clic colle le document choisi à l'endroit du curseur. Les documents déjà collés sont cochés ; la synthèse complète reste dans le presse-papiers pour coller le suivant.

Logiciel indépendant de **Dr Santé outils** (qui reste l'outil dédié à Dr Santé). Les deux peuvent tourner ensemble : dans Dr Santé, Maj+clic molette reste à Dr Santé outils (`applications_ignorees`).

## Installer

**Windows** : télécharger `MedPasteur-Windows.zip` (onglet *Releases* du dépôt), le décompresser, double-cliquer sur `MedPasteur.exe`. Si Windows affiche « Windows a protégé votre ordinateur » : **Informations complémentaires** → **Exécuter quand même**. Si votre logiciel médical tourne en mode administrateur, lancez MedPasteur de la même façon (clic droit → *Exécuter en tant qu'administrateur*).

**Mac** : télécharger `MedPasteur-Mac.zip`, double-cliquer pour le décompresser, glisser `MedPasteur` dans *Applications*. Premier lancement : **clic droit → Ouvrir → Ouvrir** (application non signée). Puis *Réglages Système → Confidentialité et sécurité* : activer « MedPasteur » dans **Accessibilité** (sans cela, macOS bloque le collage) et dans **Surveillance de l'entrée** (raccourcis). Après une mise à jour, macOS peut l'ignorer : retirer MedPasteur de la liste (bouton −), le rajouter (bouton +), puis quitter et relancer. La fenêtre de MedPasteur indique si le collage est autorisé.

**Tâche de fond** : fermer la fenêtre ne quitte pas MedPasteur. Il reste actif (icône près de l'horloge sur Windows, dans la barre des menus en haut de l'écran sur Mac) : clic sur l'icône pour rouvrir la fenêtre, copier le prompt ou quitter.

## Au quotidien

1. Une fois : bouton **Copier le prompt Heidi**, puis dans Heidi : votre modèle → tout sélectionner → coller → enregistrer. Indiquer aussi votre nom dans « Signature des documents » (il remplace `{MEDECIN}` dans les courriers et certificats).
2. Après chaque consultation : copier la synthèse Heidi, cliquer dans votre logiciel à l'endroit voulu, **Ctrl+Alt+H** (ou **Maj+clic molette**), choisir le document.
3. Le document collé reste aussi dans le presse-papiers (secours : Ctrl+V / Cmd+V) ; MedPasteur garde la synthèse en mémoire pour le document suivant.
4. Une mention `[À COMPLÉTER : …]` (élément obligatoire non dit en consultation) déclenche une alerte après le collage.

## Mise à jour automatique du prompt

Au lancement puis toutes les heures, MedPasteur télécharge le prompt de Dr Santé outils (branche `main`, version validée) et l'adapte avec les règles de `medpasteur/donnees/adaptation.json`. Si le prompt a changé, une fenêtre demande de le recopier dans Heidi (Heidi ne peut pas être modifié automatiquement). Bouton **Vérifier les mises à jour** pour ne pas attendre.

- **Modification faite dans Dr Santé outils** : reprise automatiquement, sur tous les postes.
- **Modification faite dans MedPasteur, pour tous les postes** : `adaptation.json` sur `main` (liste `ajouts` : une consigne par ligne). Reprise automatiquement **seulement si le dépôt MedPasteur est public** ; tant qu'il est privé, elle arrive avec la prochaine version du logiciel.
- **Modification propre à un poste** : bouton **Ajouter mes consignes au prompt…**, enregistrer, puis recopier le prompt.
- Si Dr Santé outils est réorganisé au point que l'adaptation n'est plus sûre (ou sans internet), l'ancien prompt est conservé et la fenêtre l'indique.
- Désactiver : `"mise_a_jour_prompt": false` dans `parametrage.json`.

## Paramétrer (sans programmer)

Bouton **Ouvrir le dossier des réglages**, puis modifier `parametrage.json` (bouton **Recharger le paramétrage** ensuite) :

- `raccourcis` : `menu_clavier` (ex. `Ctrl+Alt+H`, `Cmd+Maj+V`, `F9`) et `menu_souris` (ex. `Maj+Clic molette`, `Ctrl+Bouton latéral 1` ; boutons latéraux sur Windows seulement). Laisser `""` pour désactiver.
- `documents` : la liste des balises reconnues, dans l'ordre du menu. `libelle` = nom dans le menu ; `ligne_repere: true` = la 1re ligne du document (ex. CARDIOLOGIE) s'affiche dans le menu et n'est pas collée ; `titre: true` = les lignes `SOUS-CATÉGORIE :` et `TITRE :` ne sont pas collées, le titre nomme le document dans le menu. **Nouveau document = une ligne ici + le même modèle dans le prompt.**
- `nom_medecin` : nom écrit à la place de `{MEDECIN}` (réglable dans la fenêtre).
- `etapes` (facultatif, par document) : remplir plusieurs champs, ex. `[{"coller": "$texte"}, {"touche": "Tab", "fois": 3}, {"coller": "Texte fixe"}]`.
- `collage_automatique` : `false` = le document est seulement copié (vous collez vous-même).
- `garder_mise_en_forme` : `true` = garder `**gras**` (logiciels qui l'interprètent).
- `applications_autorisees` : si la liste n'est pas vide, collage automatique seulement dans ces logiciels (ex. `["Weda.exe"]`), copie simple ailleurs.
- `applications_ignorees` : logiciels où le raccourci souris ne fait rien.

**Votre propre prompt** : placer un fichier `prompt_heidi.txt` dans le dossier des réglages : il remplace celui fourni **et bloque la mise à jour automatique**. Blocs facultatifs : `#@NOM_DEBUT` … `#@NOM_FIN`, gardés si `"options_prompt": {"nom": true}`.

## Sécurité et confidentialité

- Aucune donnée n'est envoyée sur internet et aucune synthèse n'est enregistrée. Le seul accès réseau télécharge le prompt depuis GitHub.
- Le collage s'arrête si une autre fenêtre passe au premier plan (jamais de données patient collées au mauvais endroit).
- Textes copiés exclus de l'historique du presse-papiers (Windows : Win+V et cloud ; Mac : marqués confidentiels).
- Aucune donnée patient dans ce dépôt (exemples des tests fictifs).

## Développement

Python 3.12 (`tkinter`, `pynput`, `pyperclip`, `pyobjc` sur Mac). `python lancer.py` pour lancer, `python -m pytest` pour les tests. Fabrication Windows/Mac : `.github/workflows/fabrication.yml`.

---
Conçu par le Dr Geoffroy Dagher.
