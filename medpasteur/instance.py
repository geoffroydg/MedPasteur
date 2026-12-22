"""Une seule instance de MedPasteur à la fois sur l'ordinateur (jamais deux
logiciels à l'écoute des mêmes raccourcis).

L'instance ouverte occupe un port local et répond à trois ordres : « identite »,
« montrer », « quitter ». L'identité (empreinte du dossier des réglages) permet
de distinguer « le même MedPasteur ouvert deux fois » de « la clé USB du
remplaçant alors que le MedPasteur du médecin remplacé tourne ».
Code sans tkinter : testé par tests/test_instance.py.
"""
from __future__ import annotations

import hashlib
import os
import socket
import time
from pathlib import Path
from typing import Callable

PORT = 47391
ORDRES = ("montrer", "quitter")
ENTETE = "MedPasteur "


def identite(dossier: Path) -> str:
    return hashlib.sha256(os.path.normcase(os.path.abspath(dossier)).encode("utf-8", "replace")).hexdigest()[:32]


def prendre_verrou(port: int = PORT) -> socket.socket | None:
    """Port réservé et à l'écoute, ou None si une autre instance l'occupe."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name != "nt":
            # Mac : sans cela, relancer juste après avoir quitté échoue pendant
            # environ une minute. (Windows : cette option autoriserait deux instances.)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", port))
        s.listen(5)  # tout de suite : c'est l'écoute qui rend le port exclusif
        return s
    except OSError:
        s.close()
        return None


def demander(ordre: str, port: int = PORT) -> str:
    """Envoie un ordre à l'instance ouverte ; renvoie sa réponse (« » si aucune)."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1) as s:
            s.settimeout(2)
            s.sendall((ordre + "\n").encode("ascii"))
            return s.makefile("r", encoding="utf-8", errors="replace").readline(200).strip()
    except OSError:
        return ""


def identite_ouverte(port: int = PORT) -> str:
    """Identité de l'instance ouverte ; « » pour une ancienne version ou un autre logiciel."""
    r = demander("identite", port)
    return r[len(ENTETE):] if r.startswith(ENTETE) else ""


def fermer_autre(port: int = PORT, delai: float = 10) -> socket.socket | None:
    """Demande à l'autre instance de quitter ; renvoie le verrou dès qu'il est libre."""
    demander("quitter", port)
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        verrou = prendre_verrou(port)
        if verrou:
            return verrou
        time.sleep(0.2)
    return None


def ecouter(verrou: socket.socket, moi: str, recevoir: Callable[[str], None]) -> None:
    """Boucle (dans un fil) : transmet « montrer » et « quitter » à `recevoir`."""
    while True:
        try:
            conn, _ = verrou.accept()
        except OSError:  # verrou fermé
            return
        try:
            with conn:
                conn.settimeout(1)
                ordre = conn.recv(100).decode("ascii", "replace").split("\n")[0].strip()
                if ordre == "identite":
                    conn.sendall(f"{ENTETE}{moi}\n".encode("ascii"))
                elif ordre in ORDRES:
                    conn.sendall(b"ok\n")
                    recevoir(ordre)
                elif not ordre:  # versions 0.3 et antérieures : simple connexion
                    recevoir("montrer")
        except OSError:
            continue
