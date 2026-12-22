"""Une seule instance ; clé USB du remplaçant face au logiciel du médecin remplacé."""
import queue
import socket
import threading

import pytest

from medpasteur import instance as ins


@pytest.fixture
def ouverte():
    """Une instance ouverte, sur un port libre."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    verrou, recus = ins.prendre_verrou(port), queue.Queue()

    def recevoir(ordre):
        recus.put(ordre)
        if ordre == "quitter":
            verrou.close()
    threading.Thread(target=ins.ecouter, args=(verrou, "abc", recevoir), daemon=True).start()
    yield port, recus
    verrou.close()


def test_jamais_deux_instances(ouverte):
    port, _ = ouverte
    assert ins.prendre_verrou(port) is None


def test_identite_montrer_et_ancienne_version(ouverte):
    port, recus = ouverte
    assert ins.identite_ouverte(port) == "abc" and recus.empty()
    assert ins.demander("montrer", port) == "ok" and recus.get(timeout=2) == "montrer"
    socket.create_connection(("127.0.0.1", port)).close()
    assert recus.get(timeout=2) == "montrer"


def test_ordre_inconnu_ignore(ouverte):
    port, recus = ouverte
    assert ins.demander("GET / HTTP/1.1\nquitter", port) == "" and recus.empty()


def test_fermer_l_autre_et_continuer(ouverte):
    port, recus = ouverte
    v = ins.fermer_autre(port, 5)
    assert recus.get(timeout=2) == "quitter" and v is not None
    v.close()


def test_autre_ne_se_ferme_pas():
    s = ins.prendre_verrou(0)
    port = s.getsockname()[1]
    assert ins.fermer_autre(port, 0.5) is None
    s.close()


def test_personne(tmp_path):
    assert ins.identite_ouverte(1) == ""
    assert ins.identite(tmp_path) == ins.identite(tmp_path / "x" / "..") != ins.identite(tmp_path / "x")
