"""T109 (relecture Fable de S4-b) : un geste de la bouche annulé par un ordre de la console ne laisse
plus de tâche « zombie » côté bouche. Sélecteur ET MoveTask (didier_vision.ai.move_task, pur) réunis,
le nœud imité au plus près : `jeu_node` vide ses sorties (corps/etat rafraîchi d'abord) après CHAQUE
callback et après chaque tick ; tout `corps/etat` publié est lu par MoveTask comme par chat_node.

Avant : « va là » de la console part au tick suivant (_ordre_console) ; _executer_ordre annule le
geste de la bouche (issue « abandonné, annulé ») puis note aussitôt l'étape du nouvel ordre — dans le
même vidage, si bien que corps/etat ne montrait jamais l'abandon. MoveTask restait ouverte, geste
accepté en vol, jusqu'à TASK_MAX_S (180 s) : la bouche croyait son geste toujours en route.
Mutation vérifiée (doit rougir) : rafraîchissement de corps/etat retiré de _executer_ordre.
"""
import os
import sys

from conftest import MONO, fabriquer

sys.path.insert(0, os.path.join(MONO, "packages", "didier_vision"))

from didier_vision.ai.move_task import MoveTask  # noqa: E402
from theatre_contrats import corps_etat  # noqa: E402
from test_corps_etat_jeu import scene  # noqa: E402

AV_BANC = {"cmd": "aller_voir", "objet": "banc", "id": "carte/banc", "origine": "david", "n": 7}


def _vider(sel, t, tache, out):
    """jeu_node._vider, puis chat_node : corps/etat -> MoveTask.on_fin_geste, réponses -> on_reply."""
    sel.rafraichir_corps(t)
    for s in sel.vider_sorties():
        out.append((t,) + s)
        if s[0] == "corps_etat":
            tache.on_fin_geste(corps_etat.decoder(s[1]).geste, t)
        elif s[0] == "chat_move_reply":
            tache.on_reply(s[1], t)


def _jouer(sel, tache, t1, evenements):
    evs, out = sorted(evenements, key=lambda e: e[0]), []
    for i in range(int(round(t1 / 0.1)) + 1):
        t = round(i * 0.1, 6)
        while evs and evs[0][0] <= t + 1e-9:
            evs.pop(0)[1](sel, t)
            _vider(sel, t, tache, out)
        sel.tick(t)
        _vider(sel, t, tache, out)
    return out


def test_t109_geste_de_la_bouche_annule_par_va_la_la_tache_se_ferme_en_le_disant():
    sel, tache = fabriquer(pools={}), MoveTask()

    def geste_bouche(s, t):
        tache.gesture_emitted("va voir le banc", False, t, gesture=AV_BANC)   # la bouche publie, puis note
        s.sur_chat_move_bouche(AV_BANC, t)

    def regisseur_accepte(s, t):
        s.sur_move_reply({"demande": AV_BANC, "effect": "accepted", "reason": None, "name": "banc",
                          "source": "director"}, t)
        s.sur_route_state("goto", t)

    out = _jouer(sel, tache, 3.0, [
        (0.0, scene), (1.0, geste_bouche), (1.1, regisseur_accepte),
        (2.0, lambda s, t: s.sur_console({"cmd": "va_la", "cible": "elephant"}, t))])
    gestes = [corps_etat.decoder(o[2]).geste for o in out if o[1] == "corps_etat"]
    # corps/etat a DIT l'abandon du geste de la bouche (annulé), avant le geste de la console.
    assert [(g.demande.get("objet"), g.etat, g.raison) for g in gestes if g is not None] == [
        ("banc", "en_cours", None), ("banc", "abandonne", "annule"), ("elephant", "en_cours", None)]
    assert tache.is_open() is False and tache.last_close == "geste abandonné : annule"
    assert tache.pop_suite().fait.startswith("Ton dernier geste (aller voir « banc ») a été abandonné : ")
