"""Trajets en BOUCLE FERMÉE (seconde relecture adverse de L4c, 30/12) [sécurité] : sélecteur, régisseur et pilote de route
réels, reliés par le bus à retards de test_boucle_route, avec un cap, un tableau d'objets et quelqu'un en vue. Seuls David
et le scénariste sont joués. Instants et ordres EN DUR.

L'invariant (spec S1, 7 quinquies) : aucun déplacement ne roule sans que le sélecteur le suive ; et Didier n'est jamais planté
sans reprise si David ne l'a pas arrêté.

Mutations contrôlées (30/12) : chaque règle retirée fait rougir un test (suivi des ordres, issues, « stop » qui couvre,
reprises, relecture de la piste, sa route entre deux trajets, garde « attend un go », halte tardive)."""
import json
import math
import random
import types

import pytest

from test_boucle_route import TICK, Boucle
from theatre_contrats.objets import Objet, Pose, Tableau, decoder, encoder

BANC = "banc"
RECULER = {"cmd": "avancer", "metres": -2.0, "origine": "david"}
AVANCER = {"cmd": "avancer", "metres": 0.5, "origine": "david"}


class Scene(Boucle):
    """`objets` : nom -> (x, y), dans le monde ; `personne` : (azimut, hauteur) vue à chaque tick, ou None."""

    def __init__(self, monkeypatch, tmp_path, **kw):
        self.y = self.cap = 0.0
        self.objets, self.personne, self.sans_suivi, self._depuis = {}, None, [], None
        self.stops = 0                          # « stop » partis, pas encore lus par le régisseur
        self.en_file = []
        self.occupe = 0.0                       # le régisseur, occupé, ne lit rien avant cet instant
        super().__init__(monkeypatch, tmp_path, **kw)

    def _livrer(self, lecteur, topic, texte):
        if lecteur == "regisseur":
            self.en_file.append((topic, texte))
            self._lire()
        else:
            super()._livrer(lecteur, topic, texte)

    def _lire(self):
        if self.t < self.occupe - 1e-9:
            self.a(self.occupe, self._lire)
            return
        while self.en_file:
            topic, texte = self.en_file.pop(0)
            self.stops -= topic == "jeu/chat_move" and '"stop"' in texte
            super()._livrer("regisseur", topic, texte)

    def publier(self, auteur, topic, texte):
        self.stops += topic == "jeu/chat_move" and '"stop"' in texte
        super().publier(auteur, topic, texte)

    def _tic(self):
        v, w = self.vitesses[-1][1:] if self.vitesses else (0.0, 0.0)
        self.cap += w * TICK
        self.x += v * math.cos(self.cap) * TICK
        self.y += v * math.sin(self.cap) * TICK
        self.sel.bugs.mesurer(abs(v), abs(w), self.t, v)
        pose = types.SimpleNamespace(position=types.SimpleNamespace(x=self.x, y=self.y, z=0.0), orientation=types.SimpleNamespace(
            x=0.0, y=0.0, z=math.sin(self.cap / 2), w=math.cos(self.cap / 2)))
        for noeud in self.noeuds.values():
            noeud.abonnements["ground_truth/odom"].rappel(types.SimpleNamespace(pose=types.SimpleNamespace(pose=pose)))
            noeud._tick()
        if round(self.t / TICK) % 5 == 0:
            self.publier("perception", "scene/objets", encoder([self._objet(n) for n in self.objets], Pose(
                "monde", self.x, self.y, math.degrees(self.cap)), int(self.t * 1000)))
        if self.personne is not None:
            self.sel.sur_person_box(*self.personne, 0.9, self.t)
        self.sel.tick(self.t)
        self.sel.rafraichir_corps(self.t)
        self._surveiller()

    def _objet(self, nom):
        dx, dy = self.objets[nom][0] - self.x, self.objets[nom][1] - self.y
        d = math.hypot(dx, dy)
        az = math.degrees(math.remainder(math.atan2(dy, dx) - self.cap, 2 * math.pi))
        return Objet(id="carte/" + nom, nom=nom, x=self.objets[nom][0], y=self.objets[nom][1], emprise_m=0.5, distance_m=round(d, 2),
                     azimut_deg=round(az, 1), cote="devant", atteignable=d <= 10.0, par_etapes=d > 10.0)

    def _surveiller(self):
        """Le pilote est en manœuvre alors que rien n'est engagé au sélecteur, ni aucun « stop » en chemin : depuis quand."""
        e = self.sel.en_cours
        suivi = self.pilote._state() != "goto" or self.pilote.goto.order.name == "halte" or self.stops > 0 or (
            e is not None and e.candidat.deplacement)
        self._depuis = None if suivi else self.t if self._depuis is None else self._depuis
        if self._depuis is not None:
            self.sans_suivi.append(round(self.t - self._depuis, 1))

    def _au_selecteur(self, topic, texte):
        if topic == "scene/objets":
            self.sel.sur_tableau(decoder(texte), self.t)
        elif topic == "jeu/impro":
            self.sel.sur_impro(texte, self.t)
        elif topic == "jeu/proposition":
            self.sel.sur_proposition(texte, self.t)
        else:
            super()._au_selecteur(topic, texte)

    # ------------------------------------------------------------ ce qui arrive
    def va_voir(self, cible=BANC, n=7):
        self.publier("scenariste", "jeu/proposition", json.dumps({"n": n, "quoi": "aller_voir", "cible": cible, "pourquoi": ""}))

    def dit(self, demande):
        self.david("rehearsal/chat_move", json.dumps(demande))

    def impro(self, voulu):
        self.david("jeu/impro", voulu)

    def console(self, cmd, **champs):
        self.david("jeu/console", json.dumps({"cmd": cmd, **champs}))

    def issues(self, depuis=0.0):
        return [(t, d["name"], d["result"]) for t, d in ((t, json.loads(x)) for t, x in self.de("pilote", "route_goto_result", depuis))]

    def geste(self):
        g = self.sel.etat_corps(self.t).en_dict()["geste"]
        return g and (g["demande"]["cmd"], g["etat"])

    def en_route(self):
        return self.pilote._state() == "on" and bool(self.roule(self.t - 1.0))


@pytest.fixture
def scene(monkeypatch, tmp_path):
    """Il roule sur sa route ; à 20,0 s il est à 5 m d'un banc."""
    s = Scene(monkeypatch, tmp_path)
    s.jusqu_a(19.99)
    s.objets[BANC] = (s.x + 5.0, 0.0)
    s.jusqu_a(20.0)
    s.sel.derniers.clear()
    s.partis.clear()
    return s


def propose(s, t=20.5):
    """La proposition lue à t + 0,01, sa demande au régisseur à t + 0,02."""
    s.a(t, s.va_voir)


def test_temoin_il_va_voir_et_reprend_sa_route(scene):
    propose(scene)
    s = scene.jusqu_a(80.0)
    assert [m for _, m in s.marche()] == ["aller_voir", "go"]
    assert [(n, r) for _, n, r in s.issues()] == [("banc", "arrived")] and s.en_route() and s.sans_suivi == []


# ================================================================ 1. demande restée sans réponse
@pytest.mark.parametrize("retard", [3.2, 3.5, 5.0])
def test_1_demande_sans_reponse_stop_impro_il_ne_roule_pas(scene, retard):
    scene.occupe = 20.51 + retard
    propose(scene)
    scene.a(23.7, scene.impro, "off")
    s = scene.jusqu_a(100.0)
    assert s.marche() == [(20.51, "aller_voir"), (23.6, "stop")]
    assert s.roule(20.6 + max(retard, 3.1) + 0.3) == [] and max(s.sans_suivi, default=0.0) <= 0.3
    s.console("go")                                             # rien n'est cassé : son go le relance
    assert s.jusqu_a(110.0).en_route()


@pytest.mark.parametrize("retard", [3.2, 3.5, 5.0])
def test_1_demande_sans_reponse_impro_allumee_il_reprend_sa_route(scene, retard):
    scene.occupe = 20.51 + retard
    propose(scene)
    s = scene.jusqu_a(100.0)
    assert [m for _, m in s.marche()] == ["aller_voir", "stop", "go"] and s.en_route()
    assert max(s.sans_suivi, default=0.0) <= 0.3


def test_1_un_ordre_de_david_sans_reponse_s_arrete_aussi_et_reprend(scene):
    scene.occupe = 24.0
    scene.a(20.5, scene.dit, AVANCER)
    s = scene.jusqu_a(100.0)
    assert [m for _, m in s.marche()] == ["avancer", "stop", "go"] and s.en_route()


def test_1_un_va_la_de_la_console_sans_reponse_sur_un_trajet_c_est_le_trajet_qu_il_reprend(scene):
    """« Va là » n'a pas de reprise à lui ; le trajet qu'il remplaçait, si."""
    scene.objets["flaque"] = (scene.x + 7.0, 1.0)
    propose(scene)
    scene.a(22.0, setattr, scene, "occupe", 26.0)
    scene.a(22.1, lambda: scene.console("va_la", cible="flaque"))
    s = scene.jusqu_a(100.0)
    assert [m for _, m in s.marche()] == ["aller_voir", "aller_voir", "stop", "go"] and s.en_route()


# ================================================================ 2. accepté alors que David l'a remplacé, son ordre refusé
@pytest.mark.parametrize("retard", [0.01, 0.03, 0.2])
@pytest.mark.parametrize("eteinte", [False, True])
def test_2_l_ordre_de_david_refuse_le_trajet_qu_il_remplacait_s_arrete(scene, retard, eteinte):
    scene.retards["route_state", "selecteur"] = retard
    propose(scene)
    scene.a(20.505, scene.dit, RECULER)
    if eteinte:
        scene.a(21.0, scene.impro, "off")
    s = scene.jusqu_a(20.7)
    assert [m for _, m in s.marche()] == ["aller_voir", "avancer", "stop"] and s.pilote._state() == "off"
    s.jusqu_a(100.0)
    assert [m for _, m in s.marche(20.7)] == ([] if eteinte else ["go"]) and s.en_route() is not eteinte
    assert s.sans_suivi == [] and (not eteinte or s.roule(21.0) == [])


@pytest.mark.parametrize("retard", [0.01, 0.03, 0.2])
def test_2_l_ordre_de_david_accepte_n_est_jamais_coupe(scene, retard):
    scene.retards["rehearsal/chat_move_reply", "selecteur"] = retard
    propose(scene)
    scene.a(20.505, scene.dit, AVANCER)
    s = scene.jusqu_a(100.0)
    assert [m for _, m in s.marche()] == ["aller_voir", "avancer", "go"]
    assert [(n, r) for _, n, r in s.issues()] == [("banc", "aborted"), ("avancer 0.5 m", "arrived")] and s.en_route()


def test_2_la_route_du_trajet_lue_en_retard_n_accuse_pas_l_ordre_de_david(scene):
    """« goto » du trajet lu alors que l'ordre de David attend : occupé, le régisseur ne lui répond pas."""
    scene.retards["route_state", "selecteur"] = 0.3
    propose(scene)
    scene.a(20.55, setattr, scene, "occupe", 25.0)
    scene.a(20.6, scene.dit, AVANCER)
    s = scene.jusqu_a(100.0)
    assert s.marche()[:3] == [(20.51, "aller_voir"), (20.61, "avancer"), (23.7, "stop")] and s.en_route()


# ================================================================ 6. l'issue de l'ordre remplacé
def arrivee(s):
    """L'instant où le trajet proposé à 20,5 s arrive."""
    return next(t for t, _, r in s.issues() if r == "arrived")


T_ARRIVE = 34.4


def test_6_temoin_l_instant_de_l_arrivee(scene):
    propose(scene)
    assert arrivee(scene.jusqu_a(60.0)) == T_ARRIVE


@pytest.mark.parametrize("avant", [0.005, 0.015, 0.05, 0.2])
@pytest.mark.parametrize("retard", [0.01, 0.2, 0.7])
@pytest.mark.parametrize("lent", ["rehearsal/chat_move_reply", "route_goto_result", "route_state"])
def test_6_l_issue_du_trajet_ne_clot_pas_l_ordre_de_david(scene, avant, retard, lent):
    propose(scene)
    scene.retards[lent, "selecteur"] = retard
    scene.a(T_ARRIVE - avant, scene.dit, AVANCER)
    s = scene.jusqu_a(T_ARRIVE + 1.0)
    assert s.pilote._state() == "goto" and s.geste() == ("avancer", "en_cours")
    s.jusqu_a(100.0)
    assert s.sans_suivi == [] and s.en_route() and [m for _, m in s.marche()] == ["aller_voir", "avancer", "go"]


@pytest.mark.parametrize("retard", [0.3, 0.7])
def test_6_l_issue_lue_avant_l_accord_vaut_des_l_accord(scene, retard):
    """L'ordre de David remplace le trajet, puis il coupe la route : tout est fini avant que l'accord soit lu."""
    scene.retards["rehearsal/chat_move_reply", "selecteur"] = retard
    propose(scene, 20.5)
    scene.a(20.6, scene.dit, AVANCER)
    scene.a(20.7, scene.david, "route", "off")
    s = scene.jusqu_a(22.0)
    assert s.sel.en_cours is None and s.geste() == ("avancer", "abandonne")


@pytest.mark.parametrize("avant", [0.005, 0.015, 0.05, 0.2])
@pytest.mark.parametrize("retard", [0.01, 0.2, 0.7])
@pytest.mark.parametrize("metres", [0.5, 1.0])
def test_6_deux_ordres_de_david_rapproches_meme_nom_compris(scene, avant, retard, metres):
    """Le premier, dit à 20,5 s, arrive à 25,4 s."""
    scene.a(20.5, scene.dit, AVANCER)
    scene.jusqu_a(25.0)
    scene.retards["route_goto_result", "selecteur"] = retard
    scene.a(25.4 - avant, scene.dit, dict(AVANCER, metres=metres))
    s = scene.jusqu_a(26.4)
    assert s.pilote._state() == "goto" and s.geste() == ("avancer", "en_cours")
    s.jusqu_a(100.0)
    assert len(s.issues()) == 2 and s.sans_suivi == [] and s.en_route()


@pytest.mark.parametrize("avant", [-0.05, 0.005, 0.015, 0.05, 0.2, 3.0])
@pytest.mark.parametrize("retard", [0.01, 0.2, 0.7])
@pytest.mark.parametrize("lent", ["route_goto_result", "route_state"])
def test_6_le_meme_objet_redemande_que_le_pilote_continue_ou_recommence(scene, avant, retard, lent):
    """« Va voir le banc » redit tout près de l'arrivée du premier : une issue pour les deux, ou chacun la sienne."""
    voir = {"cmd": "aller_voir", "objet": BANC, "id": "carte/banc", "origine": "david"}
    scene.a(20.5, scene.dit, voir)
    scene.jusqu_a(25.0)
    scene.retards[lent, "selecteur"] = retard
    scene.a(T_ARRIVE - avant, scene.dit, voir)
    s = scene.jusqu_a(120.0)
    assert s.sans_suivi == [] and s.en_route() and [m for _, m in s.marche()] == ["aller_voir", "aller_voir", "go"]


# ================================================================ 7. tenu arrêté sans reprise
@pytest.mark.parametrize("retard", [0.01, 0.2, 0.7])
@pytest.mark.parametrize("attend", [0.05, 0.3, 5.0])
def test_7_tenu_arrete_un_arret_propose_n_arme_aucune_reprise(scene, retard, attend):
    """STOP IMPRO pendant que la demande part : il est tenu sur sa route. Impro rallumée : le régisseur propose un arrêt."""
    scene.retards.update({("rehearsal/state", "selecteur"): retard, ("route_state", "selecteur"): retard})
    scene.retards["jeu/chat_move", "regisseur"] = 0.1
    scene.retards["route_goto", "pilote"] = 0.1
    propose(scene)
    scene.a(20.52, scene.impro, "off")
    scene.a(20.54, scene.impro, "on")
    scene.a(20.52 + attend, lambda: scene.sel.derniers.clear())
    scene.a(20.52 + attend, scene.publier, "scenariste", "jeu/proposition", json.dumps({"quoi": "s_arreter", "pourquoi": ""}))
    s = scene.jusqu_a(100.0)
    assert [m for _, m in s.marche()] == ["aller_voir", "stop"] and s.sel.reprise is None and s.roule(21.5) == []


@pytest.mark.parametrize("attend", [0.05, 0.3, 5.0])
def test_7_tenu_arrete_aucun_trajet_ne_part(scene, attend):
    scene.retards.update({("rehearsal/state", "selecteur"): 0.7, ("route_state", "selecteur"): 0.7})
    propose(scene)
    scene.a(20.515, scene.impro, "off")
    scene.a(20.54, scene.impro, "on")
    scene.a(20.52 + attend, lambda: scene.sel.derniers.clear())
    scene.a(20.52 + attend, scene.va_voir)
    s = scene.jusqu_a(100.0)
    assert [m for _, m in s.marche()] == ["aller_voir", "stop"]


# ================================================================ 8. halte lue trop tard
@pytest.mark.parametrize("retard", [0.05, 0.21, 0.4, 0.75])
def test_8_halte_en_retard_l_etat_de_la_route_encore_apres_elle(scene, retard):
    s = scene
    s.retards.update({("route_goto", "pilote"): 5.0, ("route_state", "selecteur"): retard})
    s.a(20.5, s.proposer)                                       # un geste qui pivote : halte
    s.jusqu_a(27.0)
    assert s.pilote._state() == "arrived" and s.sel.reprise is not None
    s.retards.clear()
    assert s.jusqu_a(80.0).en_route()


def test_8_halte_en_retard_oubliee_l_arrivee_d_un_ordre_de_david_n_arme_rien(scene):
    """Il roulait quand l'issue de la halte est venue : rien à reprendre, ni alors, ni quand David l'arrête plus tard."""
    s = scene
    s.retards.update({("route_goto", "pilote"): 5.0, ("route_goto_result", "selecteur"): 1.0})
    s.a(20.5, s.proposer)
    s.a(25.9, s.david, "route", "on")
    s.jusqu_a(29.0)
    assert s.sel.route_state == "on" and s.sel.reprise is None and s.sel._t_halte_tardive is not None
    s.sel.sur_route_state("arrived", 29.1)
    assert s.sel.reprise is None


# ================================================================ 3. sa route avant un autre trajet
def test_3_en_trente_minutes_il_revient_sur_sa_route_entre_deux_trajets(monkeypatch, tmp_path):
    s = Scene(monkeypatch, tmp_path)
    s.objets = {f"o{i}": (4.0 * i, (-1) ** i * 2.0) for i in range(1, 60)}
    for t in range(20, 1800, 3):
        s.a(float(t), lambda: s.va_voir(next((n for n in s.objets if 2.5 < s._objet(n).distance_m < 9.0), BANC)))
    s.jusqu_a(1800.0)
    departs = [t for t, m in s.marche() if m == "aller_voir"]
    assert 5 <= len(departs) <= 15 and all(b - a >= 120.0 for a, b in zip(departs, departs[1:]))
    ordres = [m for _, m in s.marche()]
    assert "aller_voir aller_voir" not in " ".join(ordres) and s.sans_suivi == []


# ================================================================ 5. quelqu'un s'est approché pendant qu'il se tournait
@pytest.mark.parametrize("vue", [(0.5, 0.95), (0.5, 0.55), None], ids=["tout_pres", "a_la_borne", "perdue"])
@pytest.mark.parametrize("de_david", [False, True])
def test_5_la_piste_est_relue_avant_d_avancer(scene, vue, de_david):
    s = scene
    s.sel.pistes.perte_s = 0.3
    s.personne = (0.8, 0.3)
    s.jusqu_a(20.4)
    s.sel.en_cours = None
    if de_david:
        s.a(20.5, lambda: s.console("va_la", cible="p1"))
    else:
        s.a(20.5, s.va_voir, "personne")
    s.a(20.8, setattr, s, "personne", vue)
    s.jusqu_a(90.0)
    assert [m for _, m in s.marche()][:2] == ["tourner"] + ([] if de_david else ["go"])
    assert s.en_route() is not de_david                         # après un « va là » de la console, David relance (inchangé)


def test_5_quelqu_un_d_autre_a_pris_sa_place_il_n_avance_pas(scene):
    s = scene
    s.sel.pistes.perte_s, s.sel.pistes.nouvelle_apres_s = 0.3, 0.0
    s.personne = (0.8, 0.3)
    s.jusqu_a(20.4)
    s.sel.en_cours = None
    s.a(20.5, s.va_voir, "personne")
    s.a(20.6, setattr, s, "personne", None)
    s.a(21.1, setattr, s, "personne", (-0.8, 0.3))
    s.jusqu_a(40.0)
    assert [m for _, m in s.marche()][:2] == ["tourner", "go"]


def test_5_toujours_loin_il_avance(scene):
    scene.personne = (0.8, 0.3)
    scene.jusqu_a(20.4)
    scene.sel.en_cours = None
    scene.a(20.5, scene.va_voir, "personne")
    scene.jusqu_a(40.0)
    assert [m for _, m in scene.marche()][:2] == ["tourner", "avancer"]


# ================================================================ au hasard
ACTES = (["va_voir"] * 6 + ["quelqu_un", "geste"] * 2 + ["avance", "avance", "recule", "tourne", "voir", "voir_encore", "regarde", "arret"]
         + ["occupe"] * 3 + ["parole", "stop", "voix", "off", "on", "ignore", "eteint", "va_la"] + ["allume", "go"] * 4)


def suite_au_hasard(monkeypatch, tmp_path, graine, duree=600.0):
    """Des retards au hasard entre tous les topics, un régisseur parfois occupé, David et le scénariste au hasard.
    -> (plus long roulage sans suivi, planté sans raison, départs). `libre` : tenu par le TEST, faux dès que David l'a arrêté
    (stop, Route OFF, « ignore », STOP IMPRO, « va là » de la console, qui n'a jamais eu de reprise), jusqu'à son go."""
    h, s = random.Random(graine), Scene(monkeypatch, tmp_path)
    s.objets = {f"o{i}": (4.0 * i, (-1) ** i * 2.0) for i in range(1, 60)}
    for topic in ("jeu/chat_move", "route_goto", "route_state", "route_state_cause", "route_goto_result", "rehearsal/chat_move_reply",
                  "rehearsal/state", "route", "jeu/impro", "jeu/console"):
        for lecteur in ("pilote", "regisseur", "selecteur"):
            s.retards[topic, lecteur] = h.choice((0.005, 0.01, 0.05, 0.2))
    etat = {"libre": True, "off": False, "go": 0.0}

    def proche():
        return next((n for n in s.objets if 2.5 < s._objet(n).distance_m < 9.0), "o1")

    def voir(cible=None):
        nom = etat["cible"] = cible or proche()
        s.dit({"cmd": "aller_voir", "objet": nom, "id": "carte/" + nom, "origine": "david"})

    def go():
        if s.t < etat["go"] + 3.0:      # deux « go » rapprochés : le régisseur ignore le second (rebond), halte entre deux comprise
            return
        etat["go"] = s.t
        if etat["off"]:
            s.david("route", "on")
        etat.update(libre=etat["libre"] or s.pilote._state() != "goto", off=False)     # pendant un trajet, il ne change rien (T267)
        s.a(s.t + 1.0, s.console, "go")

    def arrete(geste, *args, **kw):
        etat.update(libre=False, off=etat["off"] or args == ("route", "off"))
        geste(*args, **kw)

    def quelqu_un():
        s.personne = (h.uniform(-1, 1), h.choice((0.3, 0.9)))
        s.va_voir("personne")
        s.a(s.t + h.choice((1.0, 8.0)), setattr, s, "personne", None)
    actes = {
        "va_voir": lambda: s.va_voir(proche()), "quelqu_un": quelqu_un, "geste": s.proposer,
        "avance": lambda: s.dit(AVANCER), "recule": lambda: s.dit(RECULER), "voir": voir, "voir_encore": lambda: voir(etat.get("cible")),
        "tourne": lambda: s.dit({"cmd": "tourner", "angle_deg": 40.0, "origine": "david"}),
        "regarde": lambda: s.dit({"cmd": "pause", "origine": "david", "cote": "gauche"}),
        "arret": lambda: s.publier("scenariste", "jeu/proposition", json.dumps({"quoi": "s_arreter", "pourquoi": ""})),
        "occupe": lambda: setattr(s, "occupe", s.t + h.choice((0.5, 3.2, 5.0))), "parole": lambda: s.sel.sur_parole("dis", s.t),
        "stop": lambda: arrete(s.console, "stop"), "voix": lambda: arrete(s.dit, {"cmd": "stop", "origine": "david"}),
        "off": lambda: None if s.t < s.occupe else arrete(s.david, "route", "off"),      # croisée avec un ordre pas encore lu : T265
        "on": lambda: (s.david("route", "on"), etat.update(off=False)),
        "ignore": lambda: arrete(s.console, "ignore"), "eteint": lambda: arrete(s.impro, "off"), "allume": lambda: s.impro("on"),
        "va_la": lambda: arrete(s.console, "va_la", cible=proche()), "go": go}
    t = 5.0
    while t < duree:
        t += h.choice((0.004, 0.015, 0.05, 0.3, 1.0, 3.0, 9.0, 30.0))
        acte = h.choice(ACTES)
        t += 1.0 if acte in ("off", "on") else 0.0      # croisées avec un autre ordre au régisseur : T265, il reste arrêté
        s.a(round(t, 3), actes[acte])
        t += 1.0 if acte in ("off", "on") else 0.0
    s.jusqu_a(duree + 40.0)
    s.david("jeu/impro", "on")
    s.jusqu_a(duree + 200.0)            # un geste au plus long, puis 40 s de silence
    # Loin de sa route après une suite d'étapes de David : jamais de reprise seule (S4-d).
    plante = etat["libre"] and not s.en_route() and s.sel.reprise is None and not s.sel.loin_de_sa_route
    return max(s.sans_suivi, default=0.0), plante, sum(m in ("aller_voir", "tourner") for _, m in s.marche())


@pytest.mark.parametrize("graine", range(12))
def test_au_hasard_rien_ne_roule_sans_suivi_et_il_n_est_jamais_plante(monkeypatch, tmp_path, graine):
    sans_suivi, plante, departs = suite_au_hasard(monkeypatch, tmp_path, graine)
    assert sans_suivi <= 1.0 and not plante and departs >= 1
