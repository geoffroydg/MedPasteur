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

from . import __version__, adaptation, extraction, icone_fond, maj_prompt, systeme
from .parametrage import (ErreurParametrage, analyser_raccourci, analyser_touche, charger, chemin_prompt,
                          dossier_donnees, dossier_reglages, enregistrer_valeur)

TITRE = "MedPasteur"
PORT = 47391  # une seule instance ; une 2e ouverture montre la fenêtre de la 1re
CONSIGNES = "mes_consignes.txt"
INTERVALLE_MAJ = 60 * 60 * 1000  # vérification du prompt : au lancement puis toutes les heures

# Palette
SARCELLE, SARCELLE_FONCE, BLEU = "#0d9488", "#0f766e", "#2563eb"
FOND, CARTE, BORD = "#f1f5f9", "#ffffff", "#e2e8f0"
TEXTE, DISCRET, VERT, ORANGE = "#0f172a", "#64748b", "#16a34a", "#d97706"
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
    """Bouton plat aux couleurs de MedPasteur (identique sur Windows et Mac)."""

    def __init__(self, parent, texte, action, principal=True, **k):
        self.c0 = SARCELLE if principal else CARTE
        self.c1 = SARCELLE_FONCE if principal else "#f8fafc"
        super().__init__(parent, text=texte, bg=self.c0, fg="white" if principal else TEXTE,
                         font=police(11, principal), padx=16, pady=8, cursor="hand2",
                         highlightthickness=0 if principal else 1, highlightbackground=BORD, **k)
        self.bind("<Enter>", lambda e: self.config(bg=self.c1))
        self.bind("<Leave>", lambda e: self.config(bg=self.c0))
        self.bind("<Button-1>", lambda e: action())


class Appli:
    def __init__(self, verrou: socket.socket) -> None:
        self.verrou = verrou
        self.racine = tk.Tk()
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
        self.synthese = ""                  # dernière synthèse Heidi (mémoire seulement)
        self.colles: set[int] = set()
        self.ecouteurs: list = []
        self.p: dict = {}
        self.chemin_param = None
        self._avaler_relache = False
        self.raccourci_souris = None
        self._maj_en_cours = False
        self._maj_erreur = ""
        self._annonce = ""                  # dernière version du prompt signalée
        self.recharger(silencieux=True)
        self._construire()
        self.icone = icone_fond.installer(self.file, dossier_donnees() / "images")
        # Fermer la fenêtre = la cacher : MedPasteur reste actif en tâche de fond
        self.racine.protocol("WM_DELETE_WINDOW", self.cacher)
        if systeme.MAC:
            self.racine.createcommand("::tk::mac::ReopenApplication", self.montrer)
        threading.Thread(target=self._ecouter_instances, daemon=True).start()
        self.racine.after(50, self._vider_file)
        self.racine.after(1500, self._maj_periodique)

    # ------------------------------------------------------------------ fenêtre
    def _carte(self, titre: str):
        cadre = tk.Frame(self.corps, bg=CARTE, highlightthickness=1, highlightbackground=BORD)
        cadre.pack(fill="x", pady=(0, 12))
        tk.Label(cadre, text=titre, bg=CARTE, fg=TEXTE, font=police(12, True)).pack(anchor="w", padx=16, pady=(12, 4))
        interieur = tk.Frame(cadre, bg=CARTE)
        interieur.pack(fill="x", padx=16, pady=(0, 14))
        return interieur

    def _construire(self) -> None:
        for w in self.racine.winfo_children():
            w.destroy()
        r = self.racine
        # Bandeau
        bandeau = tk.Canvas(r, width=480, height=96, highlightthickness=0, bg=SARCELLE)
        bandeau.pack(fill="x")
        for i in range(96):  # dégradé sarcelle -> bleu
            t = i / 96
            c = "#%02x%02x%02x" % (int(13 + 24 * t), int(148 - 49 * t), int(136 + 99 * t))
            bandeau.create_line(0, i, 2000, i, fill=c)
        if self._img is not None:
            self._petite = self._img.subsample(4, 4)
            bandeau.create_image(48, 48, image=self._petite)
        bandeau.create_text(92, 36, text="MedPasteur", anchor="w", fill="white", font=police(22, True))
        bandeau.create_text(94, 66, text="Heidi → votre logiciel médical, en un clic", anchor="w",
                            fill="#e0f2f1", font=police(11))

        self.corps = tk.Frame(r, bg=FOND)
        self.corps.pack(fill="both", padx=20, pady=16)

        # 1. Raccourcis
        c = self._carte("Coller un document")
        tk.Label(c, text="Copiez la synthèse Heidi, cliquez dans votre logiciel, puis :", bg=CARTE,
                 fg=DISCRET, font=police(10)).pack(anchor="w", pady=(0, 6))
        rc = self.p.get("raccourcis", {})
        for cle, nom in (("menu_clavier", "au clavier"), ("menu_souris", "à la souris")):
            rac = analyser_raccourci(rc.get(cle) or "")
            if not rac:
                continue
            ligne = tk.Frame(c, bg=CARTE)
            ligne.pack(anchor="w", pady=2)
            for i, partie in enumerate(str(rac).split("+")):
                if i:
                    tk.Label(ligne, text="+", bg=CARTE, fg=DISCRET, font=police(11)).pack(side="left", padx=3)
                tk.Label(ligne, text=partie, bg="#f1f5f9", fg=TEXTE, font=police(10, True), padx=8, pady=2,
                         highlightthickness=1, highlightbackground="#cbd5e1").pack(side="left")
            tk.Label(ligne, text=f"   menu des documents ({nom})", bg=CARTE, fg=TEXTE,
                     font=police(10)).pack(side="left")
        if systeme.MAC:
            ok = systeme.accessibilite_ok()
            etat = tk.Frame(c, bg=CARTE)
            etat.pack(anchor="w", pady=(10, 0))
            tk.Label(etat, text=("●  Collage autorisé par macOS" if ok else "●  Collage bloqué : autorisation macOS requise"),
                     bg=CARTE, fg=VERT if ok else ORANGE, font=police(10, True)).pack(side="left")
            if not ok:
                Bouton(etat, "Autoriser…", self.autoriser_mac, principal=False).pack(side="left", padx=10)

        # 2. Prompt Heidi
        c = self._carte("Prompt Heidi")
        tk.Label(c, text="À coller dans votre modèle Heidi, puis à recoller après chaque mise à jour.",
                 bg=CARTE, fg=DISCRET, font=police(10), wraplength=400, justify="left").pack(anchor="w", pady=(0, 6))
        self.etat_prompt = tk.Label(c, bg=CARTE, font=police(10, True), wraplength=400, justify="left")
        self.etat_prompt.pack(anchor="w", pady=(0, 8))
        ligne = tk.Frame(c, bg=CARTE)
        ligne.pack(anchor="w")
        Bouton(ligne, "Copier le prompt Heidi", self.copier_prompt).pack(side="left")
        Bouton(ligne, "Vérifier les mises à jour", lambda: self.mettre_a_jour(manuel=True),
               principal=False).pack(side="left", padx=(8, 0))
        Bouton(c, "Ajouter mes consignes au prompt…", self.ouvrir_consignes,
               principal=False).pack(anchor="w", pady=(8, 0))
        self._afficher_etat()

        # 3. Médecin
        c = self._carte("Signature des documents")
        tk.Label(c, text="Nom écrit à la place de {MEDECIN} (courriers, certificats) :", bg=CARTE,
                 fg=DISCRET, font=police(10)).pack(anchor="w", pady=(0, 6))
        ligne = tk.Frame(c, bg=CARTE)
        ligne.pack(fill="x")
        self.champ_medecin = tk.Entry(ligne, font=police(11), relief="flat", highlightthickness=1,
                                      highlightbackground="#cbd5e1", highlightcolor=SARCELLE, bg="#f8fafc", fg=TEXTE)
        self.champ_medecin.insert(0, self.p.get("nom_medecin", ""))
        self.champ_medecin.pack(side="left", fill="x", expand=True, ipady=5)
        Bouton(ligne, "Enregistrer", self.enregistrer_medecin, principal=False).pack(side="left", padx=(8, 0))

        # Pied
        pied = tk.Frame(self.corps, bg=FOND)
        pied.pack(fill="x", pady=(4, 0))
        for texte, action in (("Réglages avancés", self.ouvrir_reglages), ("Recharger", self.recharger)):
            l = tk.Label(pied, text=texte, bg=FOND, fg=BLEU, font=police(10, True), cursor="hand2")
            l.pack(side="left", padx=(0, 16))
            l.bind("<Button-1>", lambda e, a=action: a())
        q = tk.Label(pied, text="Quitter", bg=FOND, fg=DISCRET, font=police(10), cursor="hand2")
        q.pack(side="right")
        q.bind("<Button-1>", lambda e: self.quitter())
        tk.Label(self.corps, text=f"Version {__version__}  ·  Fermer la fenêtre laisse MedPasteur actif "
                                  f"({'barre des menus' if systeme.MAC else 'icône près de l’horloge'}).  ·  "
                                  "Aucune donnée patient n'est enregistrée.",
                 bg=FOND, fg=DISCRET, font=police(9), wraplength=440, justify="left").pack(anchor="w", pady=(10, 0))

    def message(self, texte: str, titre: str = TITRE, alerte: bool = False) -> None:
        self.racine.attributes("-topmost", True)
        (messagebox.showwarning if alerte else messagebox.showinfo)(titre, texte, parent=self.racine)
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
            marque.parent.mkdir(parents=True, exist_ok=True)
            marque.touch()
            ou = "l'icône de la barre des menus, en haut de l'écran" if systeme.MAC else \
                "l'icône près de l'horloge (flèche ^ si elle est masquée)"
            self.message(f"MedPasteur reste actif en tâche de fond : les raccourcis fonctionnent toujours.\n\n"
                         f"Pour rouvrir la fenêtre ou quitter : {ou}.")

    def _ecouter_instances(self) -> None:
        """Une 2e ouverture de MedPasteur demande à celle-ci de se montrer."""
        self.verrou.listen(2)
        while True:
            try:
                conn, _ = self.verrou.accept()
                conn.close()
                self.file.put(("montrer", None))
            except OSError:
                return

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
        self.message("Nom enregistré." if nom else "Nom effacé : les documents afficheront « [À COMPLÉTER : nom du médecin] ».")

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
        except queue.Empty:
            pass
        self.racine.after(50, self._vider_file)

    # -------------------------------------------------------- menu des documents
    def _attendre_relachement(self) -> None:
        debut = time.time()
        while self.enfonces and time.time() - debut < 1.5:
            self.racine.update()
            time.sleep(0.03)

    def menu_documents(self) -> None:
        cible, nom = systeme.app_active()
        texte = systeme.lire()
        docs = extraction.lister_documents(texte, self.p["documents"])
        if docs:
            if texte != self.synthese:
                self.synthese, self.colles = texte, set()
        elif self.synthese:
            # Le presse-papiers contient le dernier document collé : synthèse en mémoire
            docs = extraction.lister_documents(self.synthese, self.p["documents"])
        if not docs:
            self.message("Aucun document trouvé dans le presse-papiers.\n\nCopiez d'abord la synthèse complète "
                         "depuis Heidi, et vérifiez que le prompt Heidi de MedPasteur est bien dans votre modèle.",
                         "Rien à coller", alerte=True)
            return
        self._attendre_relachement()

        m = tk.Menu(self.racine, tearoff=0, font=police(11))
        for i, d in enumerate(docs):
            marque = "✓ " if i in self.colles else "    "
            m.add_command(label=f"{marque}{i + 1 if i < 9 else ' '}   {d.libelle}",
                          underline=len(marque) if i < 9 else -1,
                          command=lambda i=i: self.racine.after(10, self.coller_document, docs, i, cible, nom))
        m.add_separator()
        m.add_command(label="      Annuler", command=lambda: None)
        x, y = self.racine.winfo_pointerxy()
        try:
            m.tk_popup(x, y)
        finally:
            m.grab_release()

    def coller_document(self, docs, i, cible, nom) -> None:
        doc = docs[i]
        a_coller = extraction.remplacer_macros(
            extraction.preparer_collage(doc.texte, self.p.get("garder_mise_en_forme", False)),
            self.p.get("nom_medecin", ""))
        autorisees = {a.lower() for a in self.p.get("applications_autorisees", [])}
        auto = self.p.get("collage_automatique", True)
        if autorisees and nom.lower() not in autorisees:
            auto = False  # logiciel non autorisé : copie seulement
        touche = "Cmd" if systeme.MAC else "Ctrl"
        if auto and systeme.MAC and not systeme.accessibilite_ok(demander=True):
            systeme.copier(a_coller)
            self.message("macOS bloque le collage automatique : MedPasteur n'a pas l'autorisation "
                         "« Accessibilité ».\n\nLe document est copié : collez-le avec Cmd+V.\n\n"
                         "Pour le collage automatique : Réglages Système > Confidentialité et sécurité > "
                         "Accessibilité. Si MedPasteur y figure déjà, retirez-le (bouton −), ajoutez-le "
                         "à nouveau (bouton +), puis quittez et relancez MedPasteur.", alerte=True)
            self.colles.add(i)
            return
        if not auto:
            systeme.copier(a_coller)
            self.colles.add(i)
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
                    valeur = a_coller if e["coller"] == "$texte" else extraction.remplacer_macros(
                        extraction.preparer_collage(str(e["coller"])), self.p.get("nom_medecin", ""))
                    if valeur:
                        systeme.copier(valeur)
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
            systeme.copier(a_coller)
            self.message("Collage interrompu : le logiciel n'était plus au premier plan "
                         "(une autre fenêtre s'est ouverte ou a été cliquée).\n\nPar sécurité, rien n'a été "
                         f"collé automatiquement. Le document est copié : collez-le avec {touche}+V.",
                         "Collage interrompu", alerte=True)
            return
        # Le document reste dans le presse-papiers (secours : {touche}+V) ;
        # la synthèse complète est gardée en mémoire pour le document suivant.
        systeme.copier(a_coller)
        self.colles.add(i)
        self._alerter(doc)

    def _alerter(self, doc) -> None:
        manques = extraction.elements_a_completer(doc.texte)
        if manques:
            self.message("Document collé, mais un élément OBLIGATOIRE manque. Complétez-le AVANT de signer :\n\n- "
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

    def _afficher_etat(self) -> None:
        if not hasattr(self, "etat_prompt"):
            return
        try:
            a_jour = maj_prompt.empreinte(self._texte_prompt()) == self._prompt_copie()
        except (OSError, UnicodeError):
            a_jour = False
        texte = "●  Prompt copié : à jour" if a_jour else "●  Prompt à copier dans Heidi"
        if (dossier_reglages() / self.p.get("prompt", "prompt_heidi.txt")).exists():
            texte += " (prompt personnel : mise à jour automatique sans effet)"
        elif self._maj_erreur:
            texte += f"\nMise à jour impossible : {self._maj_erreur}"
        self.etat_prompt.config(text=texte, fg=VERT if a_jour and not self._maj_erreur else ORANGE)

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
            self.message("Le prompt Heidi a changé.\n\nCliquez sur « Copier le prompt Heidi », puis remplacez "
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
        for e in self.ecouteurs:
            e.stop()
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
        if systeme.MAC and not systeme.accessibilite_ok():
            self.racine.after(600, self.autoriser_mac)
        self.racine.mainloop()


def principal() -> None:
    verrou = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        verrou.bind(("127.0.0.1", PORT))
    except OSError:
        # Déjà lancé : on demande à l'instance existante de montrer sa fenêtre
        try:
            socket.create_connection(("127.0.0.1", PORT), timeout=1).close()
        except OSError:
            pass
        return
    Appli(verrou).lancer()
