"""`calibrer.py gant` (L4d-1c c-4, spec L4 décisions 51 et 57) : la table touche -> action, valeurs
gravées. Le script lit les touches par le pilote du nœud (`Gant.lire_fronts`, testé dans
test_pilotes_gant.py) ; la séance à l'écran se joue en E4, gant branché."""
import importlib.util

from conftest import MONO

_spec = importlib.util.spec_from_file_location("calibrer", MONO / "machines/telecommande/scripts/calibrer.py")
calibrer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(calibrer)

PORT = "/hote/dev/didier-gant"


def test_cinq_touches_dans_l_ordre_des_actions():
    assert calibrer.resultat_gant([0, 2, 5, 9, 11], PORT) == ({"port": PORT, "touches": {
        "suivant": 0, "stop": 2, "stop_impro": 5, "c_est_moi": 9, "regard_libre": 11}}, None)


def test_une_touche_donnee_deux_fois_arret():
    resultat, arret = calibrer.resultat_gant([0, 2, 5, 2, 11], PORT)
    assert resultat is None and "distincts" in arret


def test_les_libelles_nomment_les_cinq_actions_des_reglages():
    from telecommande_core import reglages
    assert list(calibrer.LIBELLES) == list(reglages.ACTIONS_GANT) == [
        "suivant", "stop", "stop_impro", "c_est_moi", "regard_libre"]


def test_attendre_touche_rend_la_premiere_enfoncee_par_le_pilote_du_noeud(monkeypatch):
    """La touche tenue à l'ouverture (la 2) ne compte pas ; la première enfoncée ensuite (la 9), oui."""
    import sys
    import time

    import faux_materiel
    from telecommande_core.pilotes.serie import Gant
    port = faux_materiel.Port()
    monkeypatch.setitem(sys.modules, "serial", faux_materiel.serial({PORT: port}))
    gant = Gant()
    gant.lecteur.preparer(PORT)
    gant.lecteur._fil.join(2)
    port.emettre(b"G;1;004;44\n")
    assert calibrer.attendre_touche(gant, time.monotonic() + 0.05) is None
    port.emettre(b"G;2;204;34\n")                                  # touches 2 et 9 : le front est la 9
    assert calibrer.attendre_touche(gant, time.monotonic() + 0.05) == 9


def _gant_ouvert(monkeypatch):
    import sys

    import faux_materiel
    from telecommande_core.pilotes.serie import Gant
    port = faux_materiel.Port()
    monkeypatch.setitem(sys.modules, "serial", faux_materiel.serial({PORT: port}))
    gant = Gant()
    gant.lecteur.preparer(PORT)
    gant.lecteur._fil.join(2)
    return gant, port


def test_ancien_firmware_aucune_trame_arret_rapide(monkeypatch):
    """L'ancien firmware n'émet que `<n>` à l'appui : port ouvert, santé `ok`, mais aucune trame valide ->
    `attendre_trame` rend faux à son échéance (3 s dans le script), pas 60 s plus tard."""
    import time
    gant, port = _gant_ouvert(monkeypatch)
    port.emettre(b"<2>\n<2>\n")
    debut = time.monotonic()
    assert calibrer.attendre_trame(gant, debut + 0.2) is False
    assert time.monotonic() - debut < 0.5
    assert gant.sante() == "ok"                  # ce que l'ancien calibrage prenait pour un gant prêt


def test_firmware_neuf_une_trame_suffit(monkeypatch):
    import time
    gant, port = _gant_ouvert(monkeypatch)
    port.emettre(b"G;0;000;3a\n")
    assert calibrer.attendre_trame(gant, time.monotonic() + 0.5) is True
