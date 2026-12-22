"""Fenêtre MedPasteur, raccourcis globaux, menu de collage, tâche de fond."""
from __future__ import annotations

import json
import os
import queue
import socket
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox

from pynput import keyboard, mouse

from . import (__version__, adaptation, demarrage, extraction, icone_fond, instance, maj_prompt,
               mise_en_forme, systeme)
from .parametrage import (ErreurParametrage, analyser_raccourci, analyser_touche, charger, chemin_prompt,
                          dossier_donnees, dossier_reglages, enregistrer_valeur, est_portable)

TITRE = "MedPasteur"
COPIE_TEMPORAIRE = (
    "macOS a ouvert une copie temporaire de MedPasteur : la version portable n'est pas reconnue, et le nom et "
    "les réglages affichés peuvent être ceux du médecin de cet ordinateur.\n\nQuittez MedPasteur. Glissez "
    "« MedPasteur » (seul) sur le Bureau, puis remettez-le dans son dossier (ou, sur votre Mac, dans "
    "Applications), et relancez-le.")
CONSIGNES = "mes_consignes.txt"
INTERVALLE_MAJ = 60 * 60 * 1000  # vérification du prompt : au lancement puis toutes les heures
INTERVALLE_ETAT = 10 * 1000      # état affiché et effacement de la synthèse périmée
LARGEUR = 480

# Palette
SARCELLE, SARCELLE_FONCE, BLEU = "#0d9488", "#0f766e", "#2563eb"
FOND, CARTE, BORD = "#f1f5f9", "#ffffff", "#e2e8f0"
BORD_FORT = "#cbd5e1"
TEXTE, DISCRET, VERT, ORANGE = "#0f172a", "#64748b", "#15803d", "#b45309"
POLICE = "Segoe UI" if systeme.WIN else ("Helvetica Neue" if systeme.MAC else "DejaVu Sans")

MODIF_TOUCHES = {
    keyboard.Key.ctrl: "ctrl", keyboard.Key.ctrl_l: "ctrl", keyboard.Key.ctrl_r: "ctrl",
    keyboard.Key.alt: "alt", keyboard.Key.alt_l: "alt", keyboard.Key.alt_r: "alt",
    keyboard.Key.shift: "shift", keyboard.Key.shift_l: "shift", keyboard.Key.shift_r: "shift",
    keyboard.Key.cmd: "cmd", keyboard.Key.cmd_l: "cmd", keyboard.Key.cmd_r: "cmd",
}
if hasattr(keyboard.Key, "alt_gr"):
    MODIF_TOUCHES[keyboard.Key.alt_gr] = "alt"


def police(taille: int, gras: bool = False):
    return (POLICE, taille, "bold") if gras else (POLICE, taille)


class Bouton(tk.Label):
    """Bouton plat aux couleurs de MedPasteur (identique sur Windows et Mac),
    utilisable aussi au clavier (Tab puis Entrée)."""

    def __init__(self, parent, texte, action, principal=True, **k):
        self.c0 = SARCELLE if principal else CARTE
        self.c1 = SARCELLE_FONCE if principal else "#f1f5f9"
        super().__init__(parent, text=texte, bg=self.c0, fg="white" if principal else TEXTE,
                         font=police(10, principal), padx=14, pady=6, cursor="hand2", takefocus=1,
                         highlightthickness=1, highlightbackground=SARCELLE if principal else BORD_FORT,
                         highlightcolor=TEXTE, **k)
        self.bind("<Enter>", lambda e: self.config(bg=self.c1))
        self.bind("<Leave>", lambda e: self.config(bg=self.c0))
        for evenement in ("<Button-1>", "<Return>", "<space>"):
            self.bind(evenement, lambda e: action())


class Lien(tk.Label):
    """Action secondaire : simple texte cliquable."""

    def __init__(self, parent, texte, action, couleur=BLEU, **k):
        super().__init__(parent, text=texte, bg=parent["bg"], fg=couleur, font=police(10), cursor="hand2",
                         takefocus=1, highlightthickness=1, highlightbackground=parent["bg"],
                         highlightcolor=couleur, **k)
        for evenement in ("<Button-1>", "<Return>", "<space>"):
            self.bind(evenement, lambda e: action())


class Appli:
    def __init__(self, verrou: socket.socket, racine: tk.Tk | None = None, cache: bool = False) -> None:
        self.verrou = verrou
        self.cache = cache                  # lancé avec l'ordinateur : icône seule
        self.fini = False
        self.racine = racine or tk.Tk()
        self.racine.withdraw()              # montrée une fois prête (voir lancer)
        self.racine.title(TITRE)
        self.racine.configure(bg=FOND)
        self.racine.resizable(False, False)
        try:
            self._img = tk.PhotoImage(file=str(dossier_donnees() / "images" / "icone.png"))
            self.racine.iconphoto(True, self._img)
        except tk.TclError:
            self._img = None
        self.file: queue.Queue = queue.Queue()
        self.enfonces: set[str] = set()     # modificateurs tenus (état physique)
        self.memoire = extraction.Memoire()  # dernière synthèse Heidi (mémoire vive, durée limitée)
        self.ecouteurs: list = []
        self.p: dict = {}
        self.chemin_param = None
        self._avaler_relache = False
        self.raccourci_souris = None
        self._maj_en_cours = False
        self._maj_erreur = ""
        self._annonce = ""                  # dernière version du prompt signalée
        self._m: tk.Menu | None = None      # dernier menu ouvert
        self.recharger(silencieux=True)
        self._construire()
        self.icone = icone_fond.installer(self.file, dossier_donnees() / "images")
        # Fermer la fenêtre = la cacher : MedPasteur reste actif en tâche de fond
        self.racine.protocol("WM_DELETE_WINDOW", self.cacher)
        if systeme.MAC:
            self.racine.createcommand("::tk::mac::ReopenApplication", self.montrer)
            self.racine.createcommand("::tk::mac::Quit", self.quitter)  # Cmd+Q : même sortie propre
        threading.Thread(target=instance.ecouter, daemon=True, args=(
            verrou, instance.identite(dossier_reglages()), lambda ordre: self.file.put((ordre, None)))).start()
        self.racine.after(50, self._vider_file)
        self.racine.after(1500, self._maj_periodique)
        self.racine.after(INTERVALLE_ETAT, self._etat_periodique)

    # ------------------------------------------------------------------ fenêtre
    def _carte(self, titre: str):
        cadre = tk.Frame(self.corps, bg=CARTE, highlightthickness=1, highlightbackground=BORD)
        cadre.pack(fill="x", pady=(0, 10))
        tk.Label(cadre, text=titre, bg=CARTE, fg=TEXTE, font=police(11, True)).pack(anchor="w", padx=14, pady=(10, 2))
        interieur = tk.Frame(cadre, bg=CARTE)
        interieur.pack(fill="x", padx=14, pady=(0, 12))
        return interieur

    def _note(self, parent, texte: str, **k):
        l = tk.Label(parent, text=texte, bg=CARTE, fg=DISCRET, font=police(10),
                     wraplength=LARGEUR - 64, justify="left", **k)
        l.pack(anchor="w")
        return l

    def _construire(self) -> None:
        for w in self.racine.winfo_children():
            w.destroy()
        r = self.racine
        # Bandeau
        h = 72
        bandeau = tk.Canvas(r, width=LARGEUR, height=h, highlightthickness=0, bg=SARCELLE)
        bandeau.pack(fill="x")
        for i in range(h):  # dégradé sarcelle -> bleu
            t = i / h
            c = "#%02x%02x%02x" % (int(13 + 24 * t), int(148 - 49 * t), int(136 + 99 * t))
            bandeau.create_line(0, i, 2000, i, fill=c)
        if self._img is not None:
            self._petite = self._img.subsample(5, 5)
            bandeau.create_image(42, h // 2, image=self._petite)
        bandeau.create_text(80, 27, text="MedPasteur", anchor="w", fill="white", font=police(18, True))
        bandeau.create_text(81, 51, text="De Heidi à votre logiciel médical, en un clic", anchor="w",
                            fill="#e0f2f1", font=police(10))
        if est_portable():
            t = bandeau.create_text(LARGEUR - 18, 27, text="Version portable", anchor="e", fill="#e0f2f1",
                                    font=police(9))
            bandeau.bind("<Configure>", lambda e: bandeau.coords(t, e.width - 18, 27))

        self.corps = tk.Frame(r, bg=FOND)
        self.corps.pack(fill="both", padx=16, pady=(12, 12))

        # État : la prochaine chose à faire
        etat = tk.Frame(self.corps, bg=FOND)
        etat.pack(fill="x", padx=2, pady=(0, 10))
        self.pastille = tk.Label(etat, text="●", bg=FOND, font=police(12))
        self.pastille.pack(side="left", anchor="n")
        self.bouton_mac = Bouton(etat, "Autoriser…", self.autoriser_mac)
        self.lien_oublier = Lien(etat, "Oublier", self.oublier_synthese)
        textes = tk.Frame(etat, bg=FOND)
        textes.pack(side="left", padx=(6, 0))
        self.etat_titre = tk.Label(textes, bg=FOND, fg=TEXTE, font=police(11, True), anchor="w", justify="left",
                                   wraplength=350)
        self.etat_titre.pack(anchor="w")
        self.etat_detail = tk.Label(textes, bg=FOND, fg=DISCRET, font=police(10), anchor="w", justify="left",
                                    wraplength=350)
        self.etat_detail.pack(anchor="w")

        # 1. Raccourcis
        c = self._carte("Coller un document")
        self._note(c, "Copiez la synthèse dans Heidi, cliquez là où écrire dans votre logiciel, "
                      "puis ouvrez le menu :")
        ligne = tk.Frame(c, bg=CARTE)
        ligne.pack(anchor="w", pady=(8, 0))
        rc = self.p.get("raccourcis", {})
        raccourcis = [x for x in (analyser_raccourci(rc.get(cle) or "") for cle in ("menu_clavier", "menu_souris")) if x]
        for n, rac in enumerate(raccourcis):
            if n:
                tk.Label(ligne, text="ou", bg=CARTE, fg=DISCRET, font=police(10)).pack(side="left", padx=10)
            for i, partie in enumerate(str(rac).split("+")):
                if i:
                    tk.Label(ligne, text="+", bg=CARTE, fg=DISCRET, font=police(10)).pack(side="left", padx=2)
                tk.Label(ligne, text=partie, bg="#f8fafc", fg=TEXTE, font=police(10, True), padx=7, pady=2,
                         highlightthickness=1, highlightbackground=BORD_FORT).pack(side="left")
        if not raccourcis:
            tk.Label(ligne, text="Aucun raccourci réglé (voir Réglages avancés).", bg=CARTE, fg=ORANGE,
                     font=police(10)).pack(side="left")

        # 2. Prompt Heidi
        c = self._carte("Prompt Heidi")
        self.etat_prompt = self._note(c, "")
        ligne = tk.Frame(c, bg=CARTE)
        ligne.pack(fill="x", pady=(8, 0))
        Bouton(ligne, "Copier le prompt", self.copier_prompt).pack(side="left")
        Lien(ligne, "Vérifier les mises à jour", lambda: self.mettre_a_jour(manuel=True)).pack(side="left", padx=(12, 0))
        Lien(ligne, "Mes consignes…", self.ouvrir_consignes).pack(side="left", padx=(8, 0))

        # 3. Médecin et poste
        c = self._carte("Votre nom sur les courriers et certificats")
        ligne = tk.Frame(c, bg=CARTE)
        ligne.pack(fill="x", pady=(4, 0))
        self.champ_medecin = tk.Entry(ligne, font=police(11), relief="flat", highlightthickness=1,
                                      highlightbackground=BORD_FORT, highlightcolor=SARCELLE, bg="#f8fafc",
                                      fg=TEXTE, insertbackground=TEXTE)
        self.champ_medecin.insert(0, self.p.get("nom_medecin", ""))
        self.champ_medecin.pack(side="left", fill="x", expand=True, ipady=4)
        self.champ_medecin.bind("<Return>", lambda e: self.enregistrer_medecin())
        Bouton(ligne, "Enregistrer", self.enregistrer_medecin, principal=False).pack(side="left", padx=(8, 0))
        self.etat_medecin = self._note(c, "")
        self._afficher_medecin()
        if demarrage.disponible():
            self.au_demarrage = tk.BooleanVar(self.racine, demarrage.actif())
            tk.Checkbutton(self.corps, text="Lancer au démarrage de l'ordinateur", variable=self.au_demarrage,
                           command=self.regler_demarrage, bg=FOND, activebackground=FOND, fg=TEXTE,
                           activeforeground=TEXTE, selectcolor=CARTE, font=police(10), highlightthickness=0,
                           bd=0).pack(anchor="w", pady=(0, 6))

        # Pied
        ou = "dans la barre des menus" if systeme.MAC else "près de l'horloge"
        tk.Label(self.corps, text=f"Fenêtre fermée, MedPasteur reste actif (icône {ou}). "
                                  "Aucune donnée patient n'est enregistrée.",
                 bg=FOND, fg=DISCRET, font=police(9), wraplength=LARGEUR - 40, justify="left").pack(anchor="w")
        pied = tk.Frame(self.corps, bg=FOND)
        pied.pack(fill="x", pady=(6, 0))
        Lien(pied, "Réglages avancés", self.ouvrir_reglages).pack(side="left")
        Lien(pied, "Recharger", self.recharger).pack(side="left", padx=(8, 0))
        Lien(pied, "Quitter", self.quitter).pack(side="right")
        tk.Label(pied, text=f"Version {__version__}", bg=FOND, fg=DISCRET, font=police(9)).pack(
            side="right", padx=(0, 12))
        self._afficher_etat()

    def _afficher_medecin(self, enregistre: bool = False) -> None:
        if self.p.get("nom_medecin", "").strip():
            self.etat_medecin.config(text="✓ Nom enregistré." if enregistre else
                                     "Écrit automatiquement à la place de la signature.", fg=VERT if enregistre else DISCRET)
        else:
            self.etat_medecin.config(text="À remplir : sans nom, les documents affichent « [À COMPLÉTER : nom du médecin] ».",
                                     fg=ORANGE)

    def regler_demarrage(self) -> None:
        voulu = self.au_demarrage.get()
        try:
            demarrage.regler(voulu)
        except OSError as e:
            self.au_demarrage.set(not voulu)
            self.message(f"Réglage impossible : {e}", alerte=True)

    def message(self, texte: str, titre: str = TITRE, alerte: bool = False) -> None:
        self.racine.attributes("-topmost", True)
        # Fenêtre cachée : pas de parent (sur Mac, le message y serait attaché, donc invisible)
        parent = {"parent": self.racine} if self.racine.winfo_viewable() else {}
        (messagebox.showwarning if alerte else messagebox.showinfo)(titre, texte, **parent)
        if not self.fini:
            self.racine.attributes("-topmost", False)

    def montrer(self, *_) -> None:
        self._afficher_etat()
        self.racine.deiconify()
        self.racine.lift()
        self.racine.focus_force()

    def cacher(self) -> None:
        self.racine.withdraw()
        marque = dossier_reglages() / ".fond_explique"
        if not marque.exists():
            try:
                marque.parent.mkdir(parents=True, exist_ok=True)
                marque.touch()
            except OSError:  # clé USB retirée
                pass
            ou = "l'icône de la barre des menus, en haut de l'écran" if systeme.MAC else \
                "l'icône près de l'horloge (flèche ^ si elle est masquée)"
            self.message(f"MedPasteur reste actif en tâche de fond : les raccourcis fonctionnent toujours.\n\n"
                         f"Pour rouvrir la fenêtre ou quitter : {ou}.")

    # ------------------------------------------------------------- paramétrage
    def recharger(self, silencieux: bool = False) -> None:
        try:
            self.p, self.chemin_param = charger()
        except (ErreurParametrage, ValueError, OSError) as e:
            self.message(f"Paramétrage invalide :\n\n{e}\n\nFichier : {dossier_reglages() / 'parametrage.json'}",
                         alerte=True)
            if not self.p:
                sys.exit(1)
            return
        self._ajouter_nouveaux_documents()
        self.memoire.regler(self.p.get("duree_memoire_minutes", extraction.Memoire.DUREE))
        self.memoire.colles.clear()  # la liste des documents a pu changer d'ordre
        self._ecouter()
        if not silencieux:
            self._construire()
            self.message("Paramétrage rechargé.")

    def enregistrer_medecin(self) -> None:
        nom = self.champ_medecin.get().strip()
        try:
            enregistrer_valeur(self.chemin_param, "nom_medecin", nom)
            self.p["nom_medecin"] = nom
        except (OSError, ValueError) as e:
            self.message(f"Enregistrement impossible : {e}", alerte=True)
            return
        self._afficher_medecin(enregistre=True)

    def _ecouter(self) -> None:
        for e in self.ecouteurs:
            e.stop()
        self.ecouteurs = []
        rc = self.p.get("raccourcis", {})

        def appui(k):
            if k in MODIF_TOUCHES:
                self.enfonces.add(MODIF_TOUCHES[k])

        def relache(k):
            if k in MODIF_TOUCHES:
                self.enfonces.discard(MODIF_TOUCHES[k])

        self.ecouteurs.append(keyboard.Listener(on_press=appui, on_release=relache))
        rk = analyser_raccourci(rc.get("menu_clavier") or "")
        if rk and not rk.souris:
            self.ecouteurs.append(keyboard.GlobalHotKeys({rk.pynput(): lambda: self.file.put(("menu", None))}))
        self.raccourci_souris = analyser_raccourci(rc.get("menu_souris") or "")
        if self.raccourci_souris and self.raccourci_souris.souris:
            if systeme.WIN:
                self.ecouteurs.append(mouse.Listener(win32_event_filter=self._filtre_souris_windows))
            else:
                self.ecouteurs.append(mouse.Listener(on_click=self._clic))
        for e in self.ecouteurs:
            e.daemon = True
            e.start()

    def _souris_correspond(self, bouton: str) -> bool:
        r = self.raccourci_souris
        return bool(r) and r.bouton == bouton and set(self.enfonces) == set(r.modificateurs)

    def _ignoree(self) -> bool:
        _, nom = systeme.app_active()
        return nom.lower() in {a.lower() for a in self.p.get("applications_ignorees", [])}

    def _filtre_souris_windows(self, msg, data) -> bool:
        # 0x207/0x208 : bouton du milieu ; 0x20B/0x20C : boutons latéraux
        bouton = {0x207: "middle", 0x20B: "x1" if (data.mouseData >> 16) == 1 else "x2"}.get(msg)
        ecouteur = self.ecouteurs[-1]
        if bouton and self._souris_correspond(bouton) and not self._ignoree():
            self._avaler_relache = True
            self.file.put(("menu", None))
            ecouteur.suppress_event()
        elif msg in (0x208, 0x20C) and self._avaler_relache:
            self._avaler_relache = False
            ecouteur.suppress_event()
        return True

    def _clic(self, x, y, bouton, appuye) -> None:
        if appuye and bouton == mouse.Button.middle and self._souris_correspond("middle") and not self._ignoree():
            self.file.put(("menu", None))

    def _vider_file(self) -> None:
        try:
            while True:
                action, valeur = self.file.get_nowait()
                if action == "maj":
                    self._maj_terminee(*valeur)
                    continue
                {"menu": self.menu_documents, "montrer": self.montrer, "prompt": self.copier_prompt,
                 "quitter": self.quitter}[action]()
                if self.fini:
                    return
        except queue.Empty:
            pass
        finally:  # même après une erreur : sinon les raccourcis ne répondraient plus
            if not self.fini:
                self.racine.after(50, self._vider_file)

    # -------------------------------------------------------- menu des documents
    def _attendre_relachement(self) -> None:
        debut = time.time()
        while self.enfonces and time.time() - debut < 1.5:
            self.racine.update()
            time.sleep(0.03)

    def menu_documents(self) -> None:
        cible, nom = systeme.app_active()
        presse = systeme.lire()
        if "NE JAMAIS INVENTER" in presse:  # le prompt lui-même contient toutes les balises
            self.message("Le presse-papiers contient le prompt, pas une synthèse.\n\n"
                         "Collez-le dans votre modèle Heidi, puis copiez la synthèse d'une consultation.",
                         "Rien à coller", alerte=True)
            return
        docs, de_memoire = self.memoire.documents(presse, self.p["documents"])
        if not docs:
            debut = ("Par sécurité, la synthèse précédente a été effacée de la mémoire de MedPasteur.\n\n"
                     "Recopiez la synthèse complète depuis Heidi." if self.memoire.expiree else
                     "Aucun document trouvé dans le presse-papiers.\n\nCopiez d'abord la synthèse complète "
                     "depuis Heidi.")
            self.message(debut + "\n\nSi le problème persiste, vérifiez que le prompt de MedPasteur est bien "
                         "dans votre modèle Heidi.", "Rien à coller", alerte=True)
            return
        self._attendre_relachement()
        self._detruire_menu()
        m = self._m = self._menu(docs, self.memoire.texte, de_memoire, presse, cible, nom)
        x, y = self.racine.winfo_pointerxy()
        try:
            m.tk_popup(x, y)
        finally:
            m.grab_release()

    def _menu(self, docs, synthese, de_memoire, presse, cible, nom) -> tk.Menu:
        """Menu natif : rubriques en gris, coche native devant les documents déjà collés."""
        # Mac : police du système (réglage de police ignoré ou mal rendu par les menus natifs)
        texte, titre = ({}, {}) if systeme.MAC else ({"font": police(10)}, {"font": police(9)})
        m = tk.Menu(self.racine, tearoff=0, **texte)
        self._coches = []  # à garder : Tk ne conserve pas les variables
        if de_memoire:
            # Lignes d'information, lisibles (non grisées) : les cliquer ferme le menu
            m.add_command(label=self._decrire_memoire(docs), **texte)
            if self.memoire.autre_texte(presse):
                m.add_command(label="⚠ Autre texte copié depuis : vérifiez le patient", foreground=ORANGE,
                              activeforeground=ORANGE, **texte)
            m.add_separator()
        rubrique = None
        for i, d in enumerate(docs):
            if d.groupe != rubrique:
                if rubrique is not None:
                    m.add_separator()
                rubrique = d.groupe
                if d.groupe and not d.menu.startswith(d.groupe):  # « Consultation » se suffit
                    m.add_command(label=d.groupe, state="disabled", **titre)
            coche = tk.BooleanVar(self.racine, i in self.memoire.colles)
            self._coches.append(coche)
            # Le chiffre en tête : touche 1 à 9 (Windows), saisie rapide (Mac)
            m.add_checkbutton(label=f"{i + 1}   {d.menu}" if i < 9 else f"      {d.menu}", variable=coche,
                              underline=0 if i < 9 else -1,
                              command=lambda i=i: self.racine.after(
                                  10, self.coller_document, docs, i, synthese, cible, nom), **texte)
        m.add_separator()
        m.add_command(label="Oublier cette synthèse", command=self.oublier_synthese, **texte)
        m.add_command(label="Annuler", **texte)
        return m

    def _decrire_memoire(self, docs) -> str:
        heure = time.strftime("%H:%M", time.localtime(self.memoire.vue_a))
        return f"En mémoire, synthèse de {heure} : {extraction.motif_principal(docs)}"

    def oublier_synthese(self) -> None:
        """Efface la synthèse de la mémoire, et du presse-papiers si elle y est encore."""
        self._vider_presse_papiers()
        self.memoire.oublier()
        self.racine.after(200, self._detruire_menu)  # il garde les textes ; appelé depuis ce menu
        self._afficher_etat()

    def _vider_presse_papiers(self) -> None:
        """Vide le presse-papiers s'il contient encore un texte de patient venu de Heidi."""
        presse = systeme.lire()
        if self.memoire.est_a_nous(presse) or ("NE JAMAIS INVENTER" not in presse and
                                               extraction.lister_documents(presse, self.p["documents"])):
            systeme.copier("")

    def _detruire_menu(self) -> None:
        if self._m is not None:
            self._m.destroy()
            self._m = None
            self._coches = []

    def _copier_document(self, texte: str) -> None:
        """Texte simple partout ; sur Mac, aussi une version mise en forme (gras, souligné, couleur)."""
        texte = extraction.remplacer_macros(texte, self.p.get("nom_medecin", ""))
        if self.p.get("garder_mise_en_forme", False):  # ancien réglage : **gras** tel quel
            simple, formats = extraction.preparer_collage(texte, True), {}
        else:
            simple, formats = extraction.preparer_collage(texte), {}
            if mise_en_forme.mode_riche(self.p.get("mise_en_forme", "auto"), systeme.MAC):
                formats = {"html": mise_en_forme.en_html(texte), "rtf": mise_en_forme.en_rtf(texte)}
        systeme.copier(simple, **formats)
        self.memoire.dernier_copie = simple

    def coller_document(self, docs, i, synthese, cible, nom) -> None:
        doc = docs[i]
        autorisees = {a.lower() for a in self.p.get("applications_autorisees", [])}
        auto = self.p.get("collage_automatique", True)
        if autorisees and nom.lower() not in autorisees:
            auto = False  # logiciel non autorisé : copie seulement
        touche = "Cmd" if systeme.MAC else "Ctrl"
        if auto and systeme.MAC and not systeme.accessibilite_ok(demander=True):
            self._copier_document(doc.texte)
            self.message("macOS bloque le collage automatique : MedPasteur n'a pas l'autorisation "
                         "« Accessibilité ».\n\nLe document est copié : collez-le avec Cmd+V.\n\n"
                         "Pour le collage automatique : Réglages Système > Confidentialité et sécurité > "
                         "Accessibilité. Si MedPasteur y figure déjà, retirez-le (bouton −), ajoutez-le "
                         "à nouveau (bouton +), puis quittez et relancez MedPasteur.", alerte=True)
            self._colle(synthese, i)
            self._alerter(doc)
            return
        if not auto:
            self._copier_document(doc.texte)
            self._colle(synthese, i)
            self.message(f"« {doc.libelle} » est copié.\nCollez-le avec {touche}+V.")
            self._alerter(doc)
            return

        systeme.activer(cible)
        try:
            # SÉCURITÉ : on ne colle que dans le logiciel d'où le menu a été ouvert
            if not systeme.attendre_premier_plan(nom):
                raise RuntimeError("FENETRE")
            for e in doc.etapes or [{"coller": "$texte"}]:
                if systeme.app_active()[1] != nom:
                    raise RuntimeError("FENETRE")
                if "coller" in e:
                    valeur = doc.texte if e["coller"] == "$texte" else str(e["coller"])
                    if valeur:
                        self._copier_document(valeur)
                        time.sleep(0.15)
                        if not systeme.MAC:
                            systeme.relacher_modificateurs()
                        systeme.coller()
                        time.sleep(0.35)
                elif "touche" in e:
                    r = analyser_touche(e["touche"])
                    for _ in range(int(e.get("fois", 1))):
                        systeme.appuyer(r)
                        time.sleep(int(e.get("pause", 0)) / 1000)
                elif "pause" in e:
                    time.sleep(min(int(e["pause"]), 10000) / 1000)
        except RuntimeError:
            self._copier_document(doc.texte)
            self.message("Collage interrompu : le logiciel n'était plus au premier plan "
                         "(une autre fenêtre s'est ouverte ou a été cliquée).\n\nPar sécurité, rien n'a été "
                         f"collé automatiquement. Le document est copié : collez-le avec {touche}+V.",
                         "Collage interrompu", alerte=True)
            self._alerter(doc)
            return
        # Le document reste dans le presse-papiers (secours : {touche}+V) ;
        # la synthèse complète est gardée en mémoire pour le document suivant.
        self._copier_document(doc.texte)
        self._colle(synthese, i)
        self._alerter(doc)

    def _colle(self, synthese: str, i: int) -> None:
        self.memoire.marquer_colle(synthese, i)
        self._afficher_etat()

    def _alerter(self, doc) -> None:
        manques = extraction.elements_a_completer(doc.texte)
        if manques:
            self.message("Un élément OBLIGATOIRE manque dans ce document. Complétez-le AVANT de signer :\n\n- "
                         + "\n- ".join(manques), "Élément obligatoire manquant", alerte=True)

    # ------------------------------------------------------------------- prompt
    def _texte_prompt(self) -> str:
        texte = chemin_prompt(self.p).read_text(encoding="utf-8-sig")
        texte = extraction.filtrer_prompt(texte, self.p.get("options_prompt", {}))
        consignes = dossier_reglages() / CONSIGNES
        if consignes.exists():
            texte = adaptation.ajouter_consignes(texte, consignes.read_text(encoding="utf-8-sig"))
        return texte.rstrip("\n")

    def _prompt_copie(self) -> str:
        try:
            return (dossier_reglages() / ".prompt_copie").read_text(encoding="utf-8").strip()
        except OSError:
            return ""

    def copier_prompt(self) -> None:
        try:
            texte = self._texte_prompt()
            systeme.copier(texte)
        except (OSError, UnicodeError) as e:
            self.message(f"Prompt illisible : {e}", alerte=True)
            return
        try:
            dossier_reglages().mkdir(parents=True, exist_ok=True)
            (dossier_reglages() / ".prompt_copie").write_text(maj_prompt.empreinte(texte), encoding="utf-8")
        except OSError:
            pass
        self._afficher_etat()
        self.message("Prompt Heidi copié.\n\nDans Heidi : ouvrez votre modèle, sélectionnez tout, collez, "
                     "puis enregistrez.")

    def _etat_periodique(self) -> None:
        try:
            if self.memoire.perimee():
                if self.memoire.minutes:  # 0 = ne rien garder : le document copié doit rester collable
                    self._vider_presse_papiers()
                self.memoire.purger()
            if self.racine.winfo_viewable():
                self._afficher_etat()
        finally:
            self.racine.after(INTERVALLE_ETAT, self._etat_periodique)

    def _afficher_etat(self) -> None:
        if not hasattr(self, "etat_prompt"):
            return
        copie = self._prompt_copie()
        try:
            a_jour = maj_prompt.empreinte(self._texte_prompt()) == copie
        except (OSError, UnicodeError):
            a_jour = False
        if a_jour:
            texte = "✓ Copié et à jour. MedPasteur vous préviendra s'il change."
        elif copie:
            texte = "Le prompt a changé : copiez-le, puis remplacez tout le contenu de votre modèle Heidi."
        else:
            texte = "À copier une fois, puis à coller dans votre modèle Heidi à la place de son contenu."
        if (dossier_reglages() / self.p.get("prompt", "prompt_heidi.txt")).exists():
            texte += "\nPrompt personnel : la mise à jour automatique est sans effet."
        elif self._maj_erreur:
            texte += f"\nMise à jour impossible : {self._maj_erreur}"
        self.etat_prompt.config(text=texte, fg=VERT if a_jour and not self._maj_erreur else ORANGE)
        self._afficher_prochaine_etape(a_jour, bool(copie))

    def _afficher_prochaine_etape(self, a_jour: bool, deja_copie: bool) -> None:
        """En haut de la fenêtre : un seul état, et le geste suivant."""
        self.bouton_mac.pack_forget()
        self.lien_oublier.pack_forget()
        docs = extraction.lister_documents(self.memoire.texte, self.p["documents"])
        couleur = ORANGE
        if not systeme.accessibilite_ok():
            titre, detail = "Collage bloqué par macOS", "Une autorisation est nécessaire, une seule fois."
            self.bouton_mac.pack(side="right")
        elif docs:
            couleur, n = VERT, len(self.memoire.colles)
            titre = extraction.motif_principal(docs)
            detail = (f"Synthèse de {time.strftime('%H:%M', time.localtime(self.memoire.vue_a))}  ·  "
                      f"{n} document{'s' if n > 1 else ''} collé{'s' if n > 1 else ''} sur {len(docs)}")
            self.lien_oublier.pack(side="right")
        elif not a_jour:
            titre = "Recopiez le prompt dans Heidi" if deja_copie else "Première étape : le prompt Heidi"
            detail = "Bouton « Copier le prompt » ci-dessous."
        else:
            couleur, titre = VERT, "Prêt"
            detail = "Copiez une synthèse Heidi, puis ouvrez le menu."
        self.pastille.config(fg=couleur)
        self.etat_titre.config(text=titre)
        self.etat_detail.config(text=detail)

    def _maj_periodique(self) -> None:
        if self.p.get("mise_a_jour_prompt", True):
            self.mettre_a_jour()
        self.racine.after(INTERVALLE_MAJ, self._maj_periodique)

    def mettre_a_jour(self, manuel: bool = False) -> None:
        """Téléchargement en arrière-plan : la fenêtre et les raccourcis restent libres."""
        if self._maj_en_cours:
            return
        self._maj_en_cours = True
        balises = [d["balise"] for d in self._documents_fournis()]

        def travail():
            erreur = ""
            try:
                maj_prompt.synchroniser(balises)
            except adaptation.ErreurAdaptation as e:
                erreur = f"Dr Santé outils a changé de structure ({e}). L'ancien prompt est conservé."
            except (OSError, ValueError):
                erreur = "pas de connexion à GitHub. L'ancien prompt est conservé."
            self.file.put(("maj", (erreur, manuel)))

        threading.Thread(target=travail, daemon=True).start()

    def _maj_terminee(self, erreur: str, manuel: bool) -> None:
        self._maj_en_cours = False
        self._maj_erreur = erreur
        self._ajouter_nouveaux_documents()
        self._afficher_etat()
        try:
            version = maj_prompt.empreinte(self._texte_prompt())
        except (OSError, UnicodeError):
            return
        copie = self._prompt_copie()
        nouveau = copie and version != copie and version != self._annonce
        if manuel and erreur:
            self.message("Mise à jour impossible : " + erreur, alerte=True)
        elif nouveau or (manuel and version != copie):
            self._annonce = version
            self.montrer()
            self.message("Le prompt Heidi a changé.\n\nCliquez sur « Copier le prompt », puis remplacez "
                         "tout le contenu de votre modèle dans Heidi.", "Prompt à recopier")
        elif manuel:
            self.message("Le prompt est à jour.")

    def _documents_fournis(self) -> list:
        with open(dossier_donnees() / "parametrage.json", encoding="utf-8-sig") as f:
            return json.load(f)["documents"]

    def _ajouter_nouveaux_documents(self) -> None:
        """Un nouveau type de document apparu dans le prompt entre dans le menu."""
        try:
            prompt = chemin_prompt(self.p).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            return
        connues = {d["balise"] for d in self.p["documents"]}
        self.p["documents"] += [{"balise": b, "libelle": b.replace("_", " ").capitalize()}
                                for b in adaptation.balises_du_prompt(prompt) if b not in connues]

    def ouvrir_consignes(self) -> None:
        chemin = dossier_reglages() / CONSIGNES
        try:
            if not chemin.exists():
                chemin.parent.mkdir(parents=True, exist_ok=True)
                chemin.write_text("# Écrivez vos consignes sous ces lignes (une par ligne), puis enregistrez.\n"
                                  "# Les lignes commençant par # sont ignorées. Aucune donnée patient.\n",
                                  encoding="utf-8-sig")
            if systeme.WIN:
                subprocess.Popen(["notepad.exe", str(chemin)])
            elif systeme.MAC:
                subprocess.Popen(["open", "-t", str(chemin)])
            else:
                subprocess.Popen(["xdg-open", str(chemin)])
        except OSError as e:
            self.message(f"Ouverture impossible : {e}", alerte=True)

    # ------------------------------------------------------------------ actions
    def autoriser_mac(self) -> None:
        systeme.accessibilite_ok(demander=True)
        systeme.ouvrir_reglages_accessibilite()
        self.message("Dans la fenêtre qui s'ouvre, activez « MedPasteur » dans la liste Accessibilité.\n\n"
                     "S'il y figure déjà : sélectionnez-le, bouton −, puis bouton + pour l'ajouter à nouveau "
                     "(nécessaire après chaque mise à jour).\n\nQuittez ensuite MedPasteur et relancez-le.")

    def ouvrir_reglages(self) -> None:
        d = dossier_reglages()
        d.mkdir(parents=True, exist_ok=True)
        if systeme.WIN:
            os.startfile(d)  # type: ignore[attr-defined]
        elif systeme.MAC:
            subprocess.Popen(["open", str(d)])
        else:
            subprocess.Popen(["xdg-open", str(d)])

    def quitter(self) -> None:
        if self.fini:
            return
        self.fini = True
        for e in self.ecouteurs:
            e.stop()
        try:  # ordinateur d'un confrère : ne laisser aucun texte de patient à coller
            self._vider_presse_papiers()
        except Exception:
            pass
        if self.icone is not None and hasattr(self.icone, "stop"):
            try:
                self.icone.stop()
            except Exception:
                pass
        try:
            self.verrou.close()
        except OSError:
            pass
        self.racine.destroy()

    def lancer(self) -> None:
        autorise = systeme.accessibilite_ok()
        # Lancé avec l'ordinateur : icône seule, sauf si macOS bloque le logiciel
        if not self.cache or not autorise:
            self.montrer()
        if systeme.MAC and demarrage.copie_temporaire(sys.executable):
            self.racine.after(600, lambda: self.message(COPIE_TEMPORAIRE, alerte=True))
        elif not autorise and not self.cache:
            self.racine.after(600, self.autoriser_mac)
        self.racine.mainloop()


def _reserver(racine: tk.Tk, cache: bool) -> socket.socket | None:
    """Verrou d'instance unique, après accord de l'utilisateur si un autre
    MedPasteur est ouvert ; None = ne pas démarrer."""
    verrou = instance.prendre_verrou()
    if verrou or cache:  # au démarrage de l'ordinateur : ni question ni fenêtre
        return verrou
    autre = instance.identite_ouverte()
    if autre and autre == instance.identite(dossier_reglages()):
        if systeme.MAC and demarrage.copie_temporaire(sys.executable):  # peut-être une clé USB non reconnue
            messagebox.showwarning(TITRE, COPIE_TEMPORAIRE)
        instance.demander("montrer")  # le même logiciel : on montre sa fenêtre
        return None
    if autre:
        if not messagebox.askyesno(
                TITRE, "Un autre MedPasteur est déjà ouvert sur cet ordinateur, avec d'autres réglages "
                "(celui du médecin remplacé, par exemple). Les deux ne peuvent pas fonctionner ensemble.\n\n"
                "Fermer l'autre et ouvrir le vôtre ?\n\n"
                "Oui (Yes) : le vôtre s'ouvre. Les réglages de l'autre sont conservés ; il pourra être relancé après "
                "votre départ.\nNon (No) : le vôtre ne s'ouvre pas. Attention : les documents porteraient le "
                "nom réglé dans l'autre.", icon="warning", default="yes"):
            return None
        verrou = instance.fermer_autre()
    while not verrou:
        # Ancienne version (ne sait pas se fermer à distance) ou message resté ouvert
        ou = "en haut de l'écran" if systeme.MAC else "près de l'horloge (flèche ^ si elle est masquée), clic droit"
        if not messagebox.askretrycancel(
                TITRE, "Un autre MedPasteur est encore ouvert sur cet ordinateur.\n\n"
                f"Fermez-le : « Quitter » en bas de sa fenêtre, ou icône MedPasteur {ou} > « Quitter ». Puis cliquez sur « Réessayer » "
                "(« Retry »).\n\nS'il n'y a pas d'icône, redémarrez l'ordinateur.", icon="warning"):
            return None
        verrou = instance.prendre_verrou()
    return verrou


def principal() -> None:
    cache = demarrage.ARGUMENT in sys.argv[1:]
    racine = tk.Tk()
    racine.withdraw()
    verrou = _reserver(racine, cache)
    if verrou is None:
        racine.destroy()
        return
    Appli(verrou, racine, cache).lancer()
