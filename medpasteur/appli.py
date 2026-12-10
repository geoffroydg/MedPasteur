"""Fenêtre MedPasteur, raccourcis globaux et menu de collage."""
from __future__ import annotations

import os
import queue
import socket
import subprocess
import sys
import time
import tkinter as tk
from tkinter import messagebox

from pynput import keyboard, mouse

from . import __version__, extraction, systeme
from .parametrage import (ErreurParametrage, analyser_raccourci, analyser_touche, charger,
                          chemin_prompt, dossier_reglages)

TITRE = "MedPasteur"
MODIF_TOUCHES = {
    keyboard.Key.ctrl: "ctrl", keyboard.Key.ctrl_l: "ctrl", keyboard.Key.ctrl_r: "ctrl",
    keyboard.Key.alt: "alt", keyboard.Key.alt_l: "alt", keyboard.Key.alt_r: "alt",
    keyboard.Key.shift: "shift", keyboard.Key.shift_l: "shift", keyboard.Key.shift_r: "shift",
    keyboard.Key.cmd: "cmd", keyboard.Key.cmd_l: "cmd", keyboard.Key.cmd_r: "cmd",
}
if hasattr(keyboard.Key, "alt_gr"):
    MODIF_TOUCHES[keyboard.Key.alt_gr] = "alt"


class Appli:
    def __init__(self) -> None:
        self.racine = tk.Tk()
        self.racine.title(TITRE)
        self.racine.resizable(False, False)
        self.file: queue.Queue = queue.Queue()
        self.enfonces: set[str] = set()     # modificateurs tenus (état physique)
        self.dernier_texte = ""
        self.colles: set[int] = set()
        self.ecouteurs: list = []
        self.p: dict = {}
        self.chemin_param = None
        self._avaler_relache = False
        self._construire()
        self.recharger(silencieux=True)
        self.racine.after(50, self._vider_file)
        self.racine.protocol("WM_DELETE_WINDOW", self.racine.iconify)

    # ------------------------------------------------------------------ fenêtre
    def _construire(self) -> None:
        r = self.racine
        tk.Label(r, text=TITRE, font=("Helvetica", 16, "bold")).pack(padx=20, pady=(14, 2))
        self.info = tk.Label(r, justify="left", font=("Helvetica", 11))
        self.info.pack(padx=20, pady=6)
        for texte, action in (("Copier le prompt Heidi", self.copier_prompt),
                              ("Ouvrir le dossier des réglages", self.ouvrir_reglages),
                              ("Recharger le paramétrage", self.recharger),
                              ("Quitter", self.quitter)):
            tk.Button(r, text=texte, width=32, command=action).pack(padx=20, pady=3)
        tk.Label(r, text=f"Version {__version__} — aucune donnée patient n'est enregistrée.",
                 fg="grey").pack(padx=20, pady=(8, 12))

    def _maj_info(self) -> None:
        rc = self.p.get("raccourcis", {})
        lignes = ["Dans n'importe quel logiciel, après avoir copié la synthèse Heidi :"]
        for cle, nom in (("menu_clavier", "clavier"), ("menu_souris", "souris")):
            r = analyser_raccourci(rc.get(cle) or "")
            if r:
                lignes.append(f"  • {r} = menu des documents ({nom})")
        lignes.append("Un clic sur un document le colle à l'endroit du curseur.")
        self.info.config(text="\n".join(lignes))

    def message(self, texte: str, titre: str = TITRE, alerte: bool = False) -> None:
        self.racine.attributes("-topmost", True)
        (messagebox.showwarning if alerte else messagebox.showinfo)(titre, texte, parent=self.racine)
        self.racine.attributes("-topmost", False)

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
        self._ecouter()
        self._maj_info()
        if not silencieux:
            self.message("Paramétrage rechargé.")

    def _ecouter(self) -> None:
        for e in self.ecouteurs:
            e.stop()
        self.ecouteurs = []
        rc = self.p.get("raccourcis", {})

        # Suivi des modificateurs (pour le raccourci souris et le relâchement)
        def appui(k):
            if k in MODIF_TOUCHES:
                self.enfonces.add(MODIF_TOUCHES[k])

        def relache(k):
            if k in MODIF_TOUCHES:
                self.enfonces.discard(MODIF_TOUCHES[k])

        suivi = keyboard.Listener(on_press=appui, on_release=relache)
        self.ecouteurs.append(suivi)

        rk = analyser_raccourci(rc.get("menu_clavier") or "")
        if rk and not rk.souris:
            self.ecouteurs.append(keyboard.GlobalHotKeys({rk.pynput(): lambda: self.file.put(("menu", False))}))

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
        ignorees = {a.lower() for a in self.p.get("applications_ignorees", [])}
        return nom.lower() in ignorees

    def _filtre_souris_windows(self, msg, data) -> bool:
        # 0x207/0x208 : bouton du milieu ; 0x20B/0x20C : boutons latéraux
        bouton = {0x207: "middle", 0x20B: "x1" if (data.mouseData >> 16) == 1 else "x2"}.get(msg)
        ecouteur = self.ecouteurs[-1]
        if bouton and self._souris_correspond(bouton) and not self._ignoree():
            self._avaler_relache = True
            self.file.put(("menu", True))
            ecouteur.suppress_event()
        elif msg in (0x208, 0x20C) and self._avaler_relache:
            self._avaler_relache = False
            ecouteur.suppress_event()
        return True

    def _clic(self, x, y, bouton, appuye) -> None:
        if appuye and bouton == mouse.Button.middle and self._souris_correspond("middle") and not self._ignoree():
            self.file.put(("menu", True))

    def _vider_file(self) -> None:
        try:
            while True:
                action, _ = self.file.get_nowait()
                if action == "menu":
                    self.menu_documents()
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
        if not docs:
            balises = ", ".join(f"[{d['balise']}]" for d in self.p["documents"])
            self.message("Aucun document trouvé dans le presse-papiers.\n\nCopiez d'abord la synthèse complète "
                         f"depuis Heidi (balises attendues : {balises}), et vérifiez que le prompt Heidi est à jour.",
                         "Rien à coller", alerte=True)
            return
        if texte != self.dernier_texte:
            self.dernier_texte, self.colles = texte, set()
        self._attendre_relachement()

        m = tk.Menu(self.racine, tearoff=0)
        for i, d in enumerate(docs):
            marque = "✓ " if i in self.colles else "    "
            m.add_command(label=f"{marque}{i + 1 if i < 9 else ' '}  {d.libelle}",
                          underline=len(marque) if i < 9 else -1,
                          command=lambda i=i: self.racine.after(10, self.coller_document, docs, i, texte, cible, nom))
        m.add_separator()
        m.add_command(label="    Annuler", command=lambda: None)
        x, y = self.racine.winfo_pointerxy()
        try:
            m.tk_popup(x, y)
        finally:
            m.grab_release()

    def coller_document(self, docs, i, texte_heidi, cible, nom) -> None:
        doc = docs[i]
        a_coller = extraction.preparer_collage(doc.texte, self.p.get("garder_mise_en_forme", False))
        autorisees = {a.lower() for a in self.p.get("applications_autorisees", [])}
        auto = self.p.get("collage_automatique", True)
        if autorisees and nom.lower() not in autorisees:
            auto = False  # logiciel non autorisé : copie seulement
        if not auto:
            systeme.copier(a_coller)
            self.colles.add(i)
            self.message(f"« {doc.libelle} » est copié.\nCollez-le avec {'Cmd' if systeme.MAC else 'Ctrl'}+V.")
            self._alerter(doc)
            return

        systeme.activer(cible)
        time.sleep(0.25)
        try:
            etapes = doc.etapes or [{"coller": "$texte"}]
            for e in etapes:
                # SÉCURITÉ : on ne colle que dans le logiciel d'où le menu a été ouvert
                if systeme.app_active()[1] != nom:
                    raise RuntimeError("FENETRE")
                if "coller" in e:
                    valeur = a_coller if e["coller"] == "$texte" else extraction.preparer_collage(str(e["coller"]))
                    if valeur:
                        systeme.copier(valeur)
                        time.sleep(0.15)
                        systeme.relacher_modificateurs()
                        systeme.coller()
                        time.sleep(0.3)
                elif "touche" in e:
                    r = analyser_touche(e["touche"])
                    for _ in range(int(e.get("fois", 1))):
                        systeme.appuyer(r)
                        time.sleep(int(e.get("pause", 0)) / 1000)
                elif "pause" in e:
                    time.sleep(min(int(e["pause"]), 10000) / 1000)
        except RuntimeError:
            systeme.copier(texte_heidi)
            self.message("Collage interrompu : le logiciel n'était plus au premier plan "
                         "(une autre fenêtre s'est ouverte ou a été cliquée).\n\nPar sécurité, rien d'autre "
                         "n'a été collé. Relancez le menu.", "Collage interrompu", alerte=True)
            return
        # La synthèse complète revient dans le presse-papiers : document suivant possible
        systeme.copier(texte_heidi)
        self.colles.add(i)
        self._alerter(doc)

    def _alerter(self, doc) -> None:
        manques = extraction.elements_a_completer(doc.texte)
        if manques:
            self.message("Document collé, mais un élément OBLIGATOIRE manque. Complétez-le AVANT de signer :\n\n- "
                         + "\n- ".join(manques), "Élément obligatoire manquant", alerte=True)

    # ------------------------------------------------------------------ actions
    def copier_prompt(self) -> None:
        try:
            chemin = chemin_prompt(self.p)
            texte = extraction.filtrer_prompt(chemin.read_text(encoding="utf-8-sig"), self.p.get("options_prompt", {}))
            systeme.copier(texte)
        except OSError as e:
            self.message(f"Prompt introuvable : {e}", alerte=True)
            return
        self.message("Prompt Heidi copié.\n\nDans Heidi : ouvrez votre modèle, sélectionnez tout, collez, "
                     "puis enregistrez.\n\nPour utiliser votre propre prompt : placez un fichier "
                     f"« {chemin.name} » dans le dossier des réglages.")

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
        self.racine.destroy()

    def lancer(self) -> None:
        if systeme.MAC:
            self.racine.after(500, self._conseil_mac)
        self.racine.mainloop()

    def _conseil_mac(self) -> None:
        marque = dossier_reglages() / ".conseil_mac_vu"
        if marque.exists():
            return
        self.message("Sur Mac, autorisez MedPasteur une seule fois :\n\nRéglages Système > Confidentialité et "
                     "sécurité > Accessibilité : activez « MedPasteur ».\nPuis même chose dans « Surveillance de "
                     "l'entrée ».\n\nEnsuite, quittez et relancez MedPasteur.")
        marque.parent.mkdir(parents=True, exist_ok=True)
        marque.touch()


def principal() -> None:
    # Une seule instance (sinon chaque raccourci se déclencherait deux fois)
    verrou = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        verrou.bind(("127.0.0.1", 47391))
    except OSError:
        r = tk.Tk()
        r.withdraw()
        messagebox.showinfo(TITRE, "MedPasteur est déjà lancé.")
        return
    Appli().lancer()
