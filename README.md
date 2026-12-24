# MedPasteur

Petit logiciel **Windows et Mac** : vous copiez la synthèse de **Heidi**, vous ouvrez un menu sous la souris, vous choisissez un document, il se colle dans **n'importe quel logiciel médical** (ou traitement de texte, messagerie sécurisée...).

- La **consultation** (anamnèse, examen, hypothèses diagnostiques, conclusion) se colle en un seul bloc.
- Chaque **courrier, ordonnance (imagerie, kiné, soins infirmiers...) ou certificat** se colle séparément, sans titre.

## Installer

Télécharger **un seul** fichier dans l'onglet *Releases* du dépôt :

| Votre situation | Windows | Mac |
|---|---|---|
| **Votre ordinateur** | `MedPasteur-Installation.exe` | `MedPasteur-Mac.dmg` |
| **Remplaçant, ordinateur d'un confrère** (rien à installer, clé USB possible) | `MedPasteur-Portable-Windows.zip` | `MedPasteur-Portable-Mac.zip` |

`MedPasteur-Windows.zip` et `MedPasteur-Mac.zip` contiennent le logiciel seul, sans installation ; les réglages restent sur l'ordinateur.

### Windows

1. Double-cliquer sur `MedPasteur-Installation.exe` et suivre les étapes.
2. Si « Windows a protégé votre ordinateur » s'affiche : **Informations complémentaires** → **Exécuter quand même**.
3. Si votre logiciel médical tourne en administrateur, ouvrir MedPasteur de la même façon : clic droit → **Exécuter en tant qu'administrateur**.

### Mac

Mac à puce Apple (M1 ou plus récent) seulement.

1. Double-cliquer sur `MedPasteur-Mac.dmg`, puis glisser **MedPasteur** dans **Applications**.
2. Ouvrir **MedPasteur** (double-clic). macOS le bloque la première fois (application non signée) : fermer le message, puis menu Pomme → *Réglages Système → Confidentialité et sécurité*, descendre jusqu'à *Sécurité* → **Ouvrir quand même**, et confirmer. (macOS 14 et antérieurs : clic droit → **Ouvrir** → **Ouvrir** suffit.)
3. *Réglages Système → Confidentialité et sécurité* : activer **MedPasteur** dans **Accessibilité** (collage) et dans **Surveillance de l'entrée** (raccourcis), puis quitter et relancer MedPasteur. macOS peut demander le **mot de passe administrateur** du Mac.
4. Après une mise à jour, si le collage est bloqué : dans ces deux listes, retirer MedPasteur (bouton −), le rajouter (bouton +), relancer.

### Version portable (remplaçants)

1. Décompresser le `.zip` **en entier** sur votre clé USB (Windows : clic droit → **Extraire tout**).
2. Ouvrir `MedPasteur` depuis ce dossier. « Version portable » s'affiche en haut de la fenêtre. Sur Mac, avant la première ouverture : glisser `MedPasteur` (seul) sur le Bureau, puis le remettre dans son dossier (sinon macOS peut ignorer la version portable ; voir `LISEZMOI.txt`).
3. Vos réglages (nom, raccourcis) restent dans le dossier `reglages`, à côté du logiciel : garder tous les fichiers ensemble.
4. Si « Un autre MedPasteur est déjà ouvert » s'affiche (celui du confrère) : **Oui** ferme le sien et ouvre le vôtre, avec votre nom.
5. En partant : cliquer sur **Quitter** dans la fenêtre, puis retirer la clé.

Si « Version portable » ne s'affiche pas, les réglages (et le **nom**) sont ceux de l'ordinateur : ne pas l'utiliser ainsi. Si la clé est protégée en écriture, vos réglages vont sur l'ordinateur, dans un dossier à part (`MedPasteur Portable`).

Sur Mac, l'ouverture (étape 2 ci-dessus) et les autorisations (étape 3) sont à refaire sur chaque ordinateur. Elles peuvent exiger le mot de passe administrateur : le demander au confrère avant le remplacement. Sans l'autorisation *Accessibilité*, le document est seulement copié : le coller avec Cmd+V.

## Première utilisation (une seule fois)

1. Cliquer sur **Copier le prompt**. Dans Heidi : ouvrir votre modèle, tout sélectionner, coller, enregistrer.
2. Écrire votre nom, cliquer sur **Enregistrer** : il signera les courriers et certificats.
3. Si la case est proposée, cocher **Lancer au démarrage de l'ordinateur** : MedPasteur démarre alors sans fenêtre, avec sa seule icône.

## Au quotidien

1. Dans Heidi : copier la synthèse complète.
2. Dans votre logiciel : cliquer là où le texte doit aller.
3. **Maj + clic molette** (ou **Ctrl+Alt+X** ; sur Mac Ctrl+Option+X) : le menu s'ouvre.
4. Cliquer sur le document (sous Windows, touches **1** à **9** aussi). Il se colle.
5. Document suivant : cliquer au bon endroit et rouvrir le menu, sans repasser par Heidi. Une coche ✓ marque ce qui est déjà collé.

Une mention `[À COMPLÉTER : …]` (élément obligatoire non dit en consultation) déclenche une alerte après le collage. Si rien ne se colle : Ctrl+V (Cmd+V sur Mac), le document est copié.

**Changement de patient** : MedPasteur oublie la synthèse après **15 minutes** sans collage et vide le presse-papiers s'il la contient encore. Même chose en cliquant sur **Quitter**. Quand le menu utilise une synthèse gardée en mémoire, sa première ligne donne l'heure et le premier motif : **vérifier que c'est le bon patient**. Pour l'effacer tout de suite : **Oublier cette synthèse**, en bas du menu.

**Fermer la fenêtre ne quitte pas MedPasteur** : il reste actif (icône près de l'horloge sur Windows, barre des menus en haut de l'écran sur Mac). Cliquer sur l'icône pour rouvrir ou quitter.

**Mise en forme** : sur Mac, le gras, le souligné et le rouge des signes de gravité sont collés si le logiciel les accepte (sinon texte simple). Sur Windows, toujours du texte simple.

## Mise à jour du logiciel

Au lancement (installé ou sur clé USB), s'il existe une version plus récente, MedPasteur la télécharge, la vérifie, se remplace et redémarre, sans rien demander. Les réglages sont conservés. Si une synthèse est en cours, il attend : bouton **Installer** dans la fenêtre. Si l'emplacement est en lecture seule, ou sur Mac tant que l'application n'est pas dans Applications, il propose le téléchargement. Toute fusion sur `main` publie une version installée sur tous les postes : n'y fusionner que ce qui est voulu.

## Mise à jour automatique du prompt

Au lancement puis toutes les heures, MedPasteur télécharge le prompt de Dr Santé outils (branche `main`) et l'adapte avec `medpasteur/donnees/adaptation.json`. S'il a changé, une fenêtre demande de le recopier dans Heidi (Heidi ne peut pas être modifié automatiquement). Lien **Vérifier les mises à jour** pour ne pas attendre.

- **Modification faite dans Dr Santé outils** : reprise automatiquement, sur tous les postes.
- **Modification faite dans MedPasteur, pour tous les postes** : `adaptation.json` sur `main` (liste `ajouts` : une consigne par ligne). Reprise automatiquement, sans réinstaller (le dépôt est public).
- **Modification propre à un poste** : lien **Mes consignes…**, enregistrer, puis recopier le prompt.
- Si l'adaptation n'est plus sûre (ou sans internet), l'ancien prompt est conservé et la fenêtre l'indique.
- Désactiver : `"mise_a_jour_prompt": false` dans `parametrage.json`.

## Vos propres raccourcis, dans tous les logiciels

Fenêtre MedPasteur → **Mes raccourcis…** → taper un raccourci (ex. `Ctrl+Alt+S`), le texte, **Enregistrer**.

- `{Entree}`, `{Tab}`, `{Tab 3}` : touches ; `{Pause 500}` : attente.
- `{OBSERVATION}`, `{COURRIER}`, `{KINE}`… : cette partie de la synthèse Heidi copiée.
- Exemple pour un logiciel à deux champs : `{OBSERVATION}{Tab}{KINE}`.
- Si un autre texte a été copié depuis la synthèse, rien n'est collé (sécurité patient) : la recopier.

Ce ne sont pas des scripts `.ahk` : MedPasteur ne les lit pas.

## Secours si AutoHotkey ne fonctionne plus (Dr Santé)

1. Quitter Dr Santé outils : clic droit sur son icône près de l'horloge → **Quitter**.
2. Dans MedPasteur, cocher **Secours Dr Santé**.
3. Garder dans Heidi **le prompt de Dr Santé** (ne rien changer).
4. Dans Dr Santé : **Ctrl+clic molette** = consultation adulte, **Alt+clic molette** = enfant, **Maj+clic molette** = courriers, ordonnances, certificats. Placer le curseur comme d'habitude, puis ne toucher à rien pendant le collage.
5. Décocher la case quand AutoHotkey remarche.

- Windows : mêmes collages et tabulations que `DrSante.ahk`. Mac et Linux : un seul bloc de texte, sans tabulation.
- **Non repris** : étiquette du carnet de santé, vidage du dossier patient (Ctrl+Alt+V), blocage du clavier et de la souris pendant le collage.
- Copie de `DrSante.ahk` au 19/12/2026 : si le formulaire Dr Santé change, ce mode doit être mis à jour lui aussi.
- Si le raccourci ne réagit pas sur Mac, ajouter le nom exact de Dr Santé dans `secours_dr_sante` → `applications` (`parametrage.json`).

## Linux

`MedPasteur-Linux.tar.gz` (ou `MedPasteur-Portable-Linux.tar.gz`), session X11 seulement : voir `LISEZMOI-Linux.txt` dans l'archive.


## Réglages avancés (sans programmer)

Lien **Réglages avancés** : ouvrir `parametrage.json`, modifier, enregistrer, puis lien **Recharger**.

- `raccourcis` : `menu_clavier` (ex. `Ctrl+Alt+X`, `Cmd+Maj+V`, `F9`) et `menu_souris` (ex. `Maj+Clic molette`, `Ctrl+Bouton latéral 1` ; boutons latéraux sur Windows seulement). `""` pour désactiver.
- `duree_memoire_minutes` : durée de la synthèse en mémoire (15). `0` = ne rien garder (recopier la synthèse avant chaque document).
- `mise_en_forme` : `"auto"` (mise en forme sur Mac) ou `"texte"` (texte simple partout).
- `garder_mise_en_forme` : `true` = coller les marques `**gras**` telles quelles (logiciels qui les interprètent).
- `collage_automatique` : `false` = le document est seulement copié.
- `applications_autorisees` : si la liste n'est pas vide, collage automatique seulement dans ces logiciels (ex. `["Weda.exe"]`), copie simple ailleurs.
- `applications_ignorees` : logiciels où le raccourci souris ne fait rien (Dr Santé, qui garde son propre outil).
- `documents` : les balises reconnues, dans l'ordre du menu. `groupe` = rubrique ; `libelle` = nom ; `ligne_repere: true` = la 1re ligne (ex. CARDIOLOGIE) nomme le document et n'est pas collée ; `titre: true` = même chose pour les lignes `SOUS-CATÉGORIE :` et `TITRE :` ; `repere: false` = nom seul. Cette liste est remplacée quand une nouvelle version de MedPasteur la modifie.

**Votre propre prompt** : un fichier `prompt_heidi.txt` dans le dossier des réglages remplace celui fourni **et bloque la mise à jour automatique**. Blocs facultatifs : `#@NOM_DEBUT` … `#@NOM_FIN`, gardés si `"options_prompt": {"nom": true}`.

## Sécurité et confidentialité

- Aucune donnée envoyée sur internet, aucune synthèse enregistrée sur le disque. Le seul accès réseau télécharge le prompt depuis GitHub.
- Le collage s'arrête si un autre logiciel passe au premier plan.
- Textes copiés exclus de l'historique du presse-papiers (Windows : Win+V et cloud ; Mac : marqués confidentiels).
- Aucune donnée patient dans ce dépôt (exemples des tests fictifs).

## Développement

Logiciel indépendant de **Dr Santé outils** ; les deux peuvent tourner ensemble. Python 3.12 (`tkinter`, `pynput`, `pyperclip`, `pyobjc` sur Mac). `python lancer.py` pour lancer, `python -m pytest` pour les tests. Fabrication Windows/Mac : `.github/workflows/fabrication.yml`.

---
Conçu par le Dr Geoffroy Dagher.
