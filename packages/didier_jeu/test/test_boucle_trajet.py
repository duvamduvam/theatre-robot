"""Trajets en BOUCLE FERMÉE (seconde relecture adverse de L4c, 30/12) [sécurité] : sélecteur, régisseur et pilote de route
réels, reliés par le bus à retards de test_boucle_route, avec un cap, un tableau d'objets et quelqu'un en vue. Seuls David
et le scénariste sont joués. Instants et ordres EN DUR.

L'invariant (spec S1, 7 quinquies) : aucun déplacement ne roule sans que le sélecteur le suive ; et Didier n'est jamais planté
sans reprise si David ne l'a pas arrêté.

Mutations contrôlées (30/12) : chaque règle retirée fait rougir un test (suivi des ordres, issues, redemandes, ordres perdus,
manœuvre inconnue, pilote mort, « stop » qui couvre, reprises, relecture de la piste, sa route entre deux trajets, garde « attend un go », halte tardive)."""
import json
import math
import random
import types

import pytest

from test_boucle_route import TICK, Boucle, Texte
from theatre_contrats.objets import Objet, Pose, Tableau, decoder, encoder

BANC = "banc"
RECULER = {"cmd": "avancer", "metres": -2.0, "origine": "david"}
AVANCER = {"cmd": "avancer", "metres": 0.5, "origine": "david"}
TOURNER = {"cmd": "tourner", "angle_deg": 60.0, "origine": "david"}
VOIR = {"cmd": "aller_voir", "objet": BANC, "id": "carte/banc", "origine": "david"}
# L'ordre de création des abonnements de jeu_node, ceux qui comptent ici.
LUS_PAR_TOUR = ("rehearsal/chat_move", "jeu/console", "jeu/impro", "jeu/proposition", "route_state", "route", "route_state_cause",
                "route_goto_result", "rehearsal/state", "rehearsal/chat_move_reply", "animation_state")
LATCHES = ("rehearsal/state", "route_speed_state", "route_state_cause", "route_state")


class Scene(Boucle):
    """`objets` : nom -> (x, y), dans le monde ; `personne` : (azimut, hauteur) vue à chaque tick, ou None."""

    def __init__(self, monkeypatch, tmp_path, **kw):
        self.y = self.cap = 0.0
        self.objets, self.personne, self.sans_suivi, self._depuis = {}, None, [], None
        self.stops = 0                          # « stop » partis, pas encore lus par le régisseur
        self.stops_lus = []
        self.en_file = []
        self.occupe = 0.0                       # le régisseur, occupé, ne lit rien avant cet instant, et ne bat pas (T274)…
        self.par_tour = False                   # il relit sa file comme rclpy, au lieu de l'ordre d'arrivée
        self.bat = False                        # … sauf si ce sont ses messages qui tardent
        self.perdus = 0                         # les prochaines demandes au régisseur perdues en route, « go » et « stop » exceptés (T274)
        self.va_la_parti = False                # un « va là » de la console, accepté : après lui, David relance
        super().__init__(monkeypatch, tmp_path, **kw)

    def _livrer(self, lecteur, topic, texte):
        if lecteur == "regisseur":
            if self.perdus and topic == "jeu/chat_move" and json.loads(texte)["cmd"] not in ("go", "stop"):
                self.perdus -= 1
                return
            if self.par_tour and topic in LATCHES:     # profondeur 1 : le dernier seul attend
                self.en_file = [(x, m) for x, m in self.en_file if x != topic]
            self.en_file.append((topic, texte))
            self._lire()
        else:
            if (lecteur, topic, texte) == ("pilote", "route", "off"):
                self.stops_lus.append(self.t)
            super()._livrer(lecteur, topic, texte)

    def _lire(self):
        tour = []
        if self.t < self.occupe - 1e-9:
            self.a(self.occupe, self._lire)
            return
        while self.en_file:
            if self.par_tour and not tour:      # rclpy : un message par abonnement et par tour, dans leur ordre de création
                tour = [t for t in self.regisseur.abonnements if any(t == x for x, _ in self.en_file)]
            i = 0 if not tour else [x for x, _ in self.en_file].index(tour.pop(0))
            topic, texte = self.en_file.pop(i)
            if topic == "jeu/chat_move" and '"stop"' in texte:
                self.stops -= 1
                self.stops_lus.append(self.t)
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
        self._battre()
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
        """Le pilote est en manœuvre alors que rien n'est engagé au sélecteur, ni aucun « stop » en chemin : depuis quand.
        Le pivot d'une lubie, comme la halte, survit à son engagement."""
        e = self.sel.en_cours
        suivi = self.pilote._state() != "goto" or self.regisseur.goto_policy._pivot_lubie or self.stops > 0 or (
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
        e = self.sel.en_cours
        self.va_la_parti |= e is not None and e.nom_ordre is not None and e.origine == "david" and e.candidat.action != "bouche"

    # ------------------------------------------------------------ ce qui arrive
    def va_voir(self, cible=BANC, n=7):
        self.publier("scenariste", "jeu/proposition", json.dumps({"n": n, "quoi": "aller_voir", "cible": cible, "pourquoi": ""}))

    def dit(self, demande):
        self.david("rehearsal/chat_move", json.dumps(demande))

    def impro(self, voulu):
        self.david("jeu/impro", voulu)

    def relancer_le_selecteur(self, impro=False):
        """Un neuf, qui relit les topics latchés ; l'impro est éteinte au démarrage."""
        self._nouveau_selecteur(impro)
        vars(self).pop("_au_selecteur", None)   # tuer_le_selecteur
        self.sel.bugs.etat_vu = False           # `repos` lui a dit une séance : le premier état est celui du régisseur (T194)
        self.sel.route_state = None             # … et un état de la route
        for auteur, topic in (("regisseur", "rehearsal/state"), ("pilote", "route_state_cause"), ("pilote", "route_state")):
            t, texte = self.de(auteur, topic)[-1]
            message = Texte(texte)
            message.emis, message.arrive = t, self.t
            self._au_selecteur(topic, message)

    def geler_le_selecteur(self, fin):
        """Rien n'est lu avant `fin` ; il relit ensuite comme rclpy, un message par topic et par tour (LUS_PAR_TOUR)."""
        file, tick = [], self.sel.tick
        self._au_selecteur = lambda topic, texte: file.append((topic, texte))
        self.sel.tick = lambda _t: None

        def reveil():
            vars(self).pop("_au_selecteur")
            self.sel.tick = tick
            while file:
                for topic in [t for t in LUS_PAR_TOUR if any(t == x for x, _ in file)] or [file[0][0]]:
                    self._au_selecteur(*file.pop([x for x, _ in file].index(topic)))
        self.a(fin, reveil)

    def tuer_le_selecteur(self):
        """Plus rien n'est lu ni publié."""
        rien = lambda *_, **__: None        # noqa: E731
        self.sel = types.SimpleNamespace(bugs=types.SimpleNamespace(mesurer=rien), en_cours=None, tick=rien,
                                         rafraichir_corps=rien, vider_sorties=list)
        self._au_selecteur = rien

    def tuer_le_pilote(self):
        """Plus rien n'est lu ni publié ; les roues s'arrêtent (consigne périmée au mux)."""
        self._classe_pilote = type(self.pilote)
        self.noeuds["pilote"] = types.SimpleNamespace(
            abonnements={"ground_truth/odom": types.SimpleNamespace(rappel=lambda _: None)}, publishers={},
            _tick=lambda: None, _state=lambda: "mort")
        self.vitesses.append((round(self.t, 3), 0.0, 0.0))

    def renaitre_le_pilote(self):
        self.noeuds["pilote"] = self._classe_pilote()
        self.lus = {cle: n for cle, n in self.lus.items() if cle[0] != "pilote"}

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
    s.partis[:] = [p for p in s.partis if p[2] in LATCHES]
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
    scene.occupe, scene.bat = 20.51 + retard, True
    propose(scene)
    scene.a(23.7, scene.impro, "off")
    s = scene.jusqu_a(100.0)
    assert s.marche() == [(20.51, "aller_voir"), (23.6, "stop")]
    assert s.roule(20.6 + max(retard, 3.1) + 0.3) == [] and max(s.sans_suivi, default=0.0) <= 0.3
    s.console("go")                                             # rien n'est cassé : son go le relance
    assert s.jusqu_a(110.0).en_route()


@pytest.mark.parametrize("retard", [3.2, 3.5, 5.0])
def test_1_demande_sans_reponse_impro_allumee_il_reprend_sa_route(scene, retard):
    scene.occupe, scene.bat = 20.51 + retard, True
    propose(scene)
    s = scene.jusqu_a(100.0)
    assert [m for _, m in s.marche()] == ["aller_voir", "stop", "go"] and s.en_route()
    assert max(s.sans_suivi, default=0.0) <= 0.3


@pytest.mark.parametrize("eteinte", [False, True])
def test_1_un_ordre_de_david_sans_reponse_s_arrete_aussi_et_reprend(scene, eteinte):
    """Dit à la bouche, il garde sa reprise impro éteinte : c'est la suite de sa demande."""
    scene.occupe, scene.bat = 24.0, True
    if eteinte:
        scene.impro("off")
    scene.a(20.5, scene.dit, AVANCER)
    s = scene.jusqu_a(100.0)
    assert [m for _, m in s.marche()] == ["avancer", "stop", "go"] and s.en_route()


def test_1_un_va_la_de_la_console_sans_reponse_sur_un_trajet_c_est_le_trajet_qu_il_reprend(scene):
    """« Va là » n'a pas de reprise à lui ; le trajet qu'il remplaçait, si."""
    scene.objets["flaque"] = (scene.x + 7.0, 1.0)
    propose(scene)
    scene.bat = True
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
    """« goto » du trajet lu alors que l'ordre de David attend : lue en retard, le régisseur ne lui répond pas."""
    scene.retards["route_state", "selecteur"] = 0.3
    propose(scene)
    scene.bat = True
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


# ================================================================ 6 bis. le même objet redemandé, puis un autre ordre
def va_la(s):
    s.console("va_la", cible=BANC)


@pytest.mark.parametrize("premier", [va_la, Scene.va_voir], ids=["de_david", "invente"])
def test_6_redemande_puis_un_autre_ordre_puis_route_on_il_roule(scene, premier):
    """Le pilote continue le premier trajet : la redemande n'a ni « goto » ni issue à elle."""
    scene.a(20.5, premier, scene)
    scene.a(23.5, va_la, scene)
    scene.a(25.0, scene.dit, TOURNER)
    scene.a(26.5, scene.david, "route", "on")
    s = scene.jusqu_a(150.0)
    assert [m for _, m in s.marche()] == ["aller_voir", "aller_voir", "tourner"] and s.en_route()


def test_6_redemande_puis_un_autre_ordre_il_finit_et_reprend_sa_route(scene):
    scene.a(20.5, va_la, scene)
    scene.a(23.5, va_la, scene)
    scene.a(25.0, scene.dit, TOURNER)
    s = scene.jusqu_a(100.0)
    assert s.marche()[2:] == [(25.01, "tourner"), (45.7, "go")] and s.en_route()     # arrivé à 28,5 s, 17,1 s de silence


@pytest.mark.parametrize("suite, reprise", [
    ([(25.0, Scene.dit, TOURNER), (26.0, Scene.dit, VOIR)], 53.7),                             # arrivé à 36,5 s
    ([(25.0, Scene.dit, VOIR)], 53.9),                                                         # une troisième fois : 34,6 s
    ([(25.0, Scene.console, "stop"), (25.4, Scene.console, "go"), (25.7, Scene.dit, VOIR)], 52.7),      # arrêté : 35,5 s
], ids=["apres_un_autre", "trois_fois", "apres_stop_et_go"])
def test_6_redemande_encore_l_arrivee_est_la_sienne(scene, suite, reprise):
    """Son issue allait à la redemande déjà finie : « en cours » jusqu'à 96 s, reprise à 113 s."""
    for t in (20.5, 23.0):
        scene.a(t, scene.dit, VOIR)
    for t, geste, *args in suite:
        scene.a(t, geste, scene, *args)
    s = scene.jusqu_a(100.0)
    assert s.marche()[-1] == (reprise, "go") and [m for _, m in s.marche()].count("go") == 1 + (len(suite) == 3) and s.en_route()


def test_6_redemande_puis_un_ordre_fini_avant_que_son_accord_soit_lu(scene):
    """Son issue l'attendait : lue avec l'accord, elle ferme aussi la redemande."""
    scene.a(20.5, scene.dit, VOIR)
    scene.a(23.0, scene.dit, VOIR)
    scene.a(24.0, scene.retards.update, {("rehearsal/chat_move_reply", "selecteur"): 0.7})
    scene.a(25.0, scene.dit, AVANCER)
    scene.a(25.2, scene.david, "route", "on")
    s = scene.jusqu_a(60.0)
    assert [m for _, m in s.marche()] == ["aller_voir", "aller_voir", "avancer"] and s.en_route()


@pytest.mark.parametrize("premiers", [(VOIR, dict(VOIR, objet="flaque", id="carte/flaque")), (AVANCER, AVANCER)], ids=["objets", "gestes"])
def test_6_deux_ordres_differents_arretes_chacun_a_son_issue(scene, premiers):
    """Prise pour une redemande, le second sortait de la file, et son issue finissait l'ordre d'après, qui roulait sans suivi."""
    scene.objets["flaque"] = (scene.x + 7.0, 1.0)
    scene.a(20.5, scene.dit, premiers[0])
    scene.a(21.0, scene.retards.update, {("route_goto_result", "selecteur"): 0.7, ("rehearsal/chat_move_reply", "selecteur"): 0.9})
    for t, geste, *args in [(23.0, scene.dit, premiers[1]), (23.3, scene.console, "stop"), (23.5, scene.console, "go"),
                            (23.8, scene.dit, TOURNER)]:
        scene.a(t, geste, *args)
    s = scene.jusqu_a(24.9)
    assert s.geste() == ("tourner", "en_cours") and s.pilote._state() == "goto"
    s.jusqu_a(80.0)
    assert s.sans_suivi == [] and [m for _, m in s.marche()][-2:] == ["tourner", "go"] and s.en_route()


@pytest.mark.parametrize("lent", ["route_goto_result", "route_state", "rehearsal/chat_move_reply"])
@pytest.mark.parametrize("retard", [0.01, 0.2, 0.7])
@pytest.mark.parametrize("apres", [0.05, 0.3, 3.0])
def test_6_redemande_que_le_pilote_recommence_l_ordre_suivant_refuse_l_arrete(scene, apres, retard, lent):
    """Une Route ON vient de couper le premier : la redemande a son propre « goto ». L'ordre suivant est refusé : elle roule
    encore, elle n'est pas oubliée."""
    scene.a(20.5, scene.dit, VOIR)
    scene.jusqu_a(22.0)
    scene.retards[lent, "selecteur"] = retard
    scene.a(23.0, scene.david, "route", "on")
    scene.a(23.05, scene.dit, VOIR)
    scene.a(23.05 + apres, scene.dit, RECULER)
    s = scene.jusqu_a(23.5 + apres + retard)
    assert [m for _, m in s.marche()] == ["aller_voir", "aller_voir", "avancer", "stop"] and s.pilote._state() == "off"
    assert s.jusqu_a(100.0).en_route()


def test_6_redemande_arretee_pas_encore_lue_garde_sa_place(scene):
    """Les demandes de 104,2 à 106,5 s sont lues à 107 s : le premier tour finit (106,1 s) avant la redemande et son « stop ».
    Elle a son propre tour, vite annulé : cette annulation finissait la troisième, coupée en plein mouvement à 108,2 s."""
    tour = {"cmd": "tour_de", "objet": BANC, "id": "carte/banc", "sens": "gauche", "origine": "david"}
    scene.regisseur._tours = {BANC: types.SimpleNamespace(x=scene.objets[BANC][0], y=0.0, radius=2.0)}
    scene.a(20.5, scene.dit, tour)
    for t, geste, *args in [(104.2, scene.dit, tour), (104.8, scene.console, "stop"), (106.0, scene.console, "go"), (106.5, scene.dit, tour)]:
        scene.a(t - 0.01, scene.retards.update, {(x, "regisseur"): 107.0 - t + (x == "jeu/console") for x in ("jeu/chat_move", "jeu/console")})
        scene.a(t, geste, *args)
    s = scene.jusqu_a(150.0)
    assert [m for _, m in s.marche()] == ["tour_de", "tour_de", "stop", "go", "tour_de"] and s.sans_suivi == []
    assert s.pilote._state() == "goto" and [r for _, _, r in s.issues()] == ["arrived", "aborted"]


def test_6_redemande_deja_partie_puis_arretee_garde_sa_place(scene):
    """Une Route ON coupe le premier, la redemande a son propre « goto », un STOP l'annule. L'issue du premier, en retard, ne la
    retire pas : la sienne finirait la troisième, qui roule."""
    scene.a(20.5, scene.dit, VOIR)
    scene.a(22.9, scene.retards.update, {("route_goto_result", "selecteur"): 1.0})
    for t, geste, *args in [(23.0, scene.david, "route", "on"), (23.05, scene.dit, VOIR), (23.3, scene.console, "stop"),
                            (23.6, scene.console, "go"), (23.8, scene.dit, VOIR)]:
        scene.a(t, geste, *args)
    s = scene.jusqu_a(25.0)
    assert [r for _, _, r in s.issues()] == ["aborted", "aborted"] and s.pilote._state() == "goto"
    assert s.geste() == ("aller_voir", "en_cours")
    s.jusqu_a(80.0)
    assert [m for _, m in s.marche()].count("stop") == 1 and s.sans_suivi == [] and s.en_route()


# ================================================================ 1 bis. demande perdue (régisseur absent ou relancé)
def perd(s, t, geste, *args):
    """Le geste de David à t : la demande qui en part n'arrive jamais."""
    s.a(t - 0.01, setattr, s, "perdus", 1)
    s.a(t, geste, s, *args)


def test_1_perdu_puis_redit_plus_tard_la_reponse_est_a_lui(scene):
    """Elle allait à l'ancien : stop en plein mouvement, à 83,1 s."""
    deux = dict(AVANCER, metres=2.0)
    perd(scene, 20.6, Scene.dit, deux)
    scene.a(80.0, scene.dit, deux)
    s = scene.jusqu_a(100.0)
    assert s.marche() == [(20.61, "avancer"), (23.7, "stop"), (40.8, "go"), (80.01, "avancer")]
    assert [(n, r) for _, n, r in s.issues()] == [("avancer 2 m", "arrived")]


def test_1_lu_en_retard_puis_redit_le_second_va_au_bout(scene):
    """Messages en retard : à 26,5 s il lit la demande, le « stop » de 23,7 s et la redemande. Chacune a sa réponse et son issue :
    oubliée trop tôt, la première donnait les siennes à la seconde."""
    scene.occupe, scene.bat = 26.5, True
    scene.a(20.6, scene.dit, dict(AVANCER, metres=2.0))
    scene.a(25.0, scene.dit, dict(AVANCER, metres=2.0))
    s = scene.jusqu_a(80.0)
    assert [m for _, m in s.marche()] == ["avancer", "stop", "avancer", "go"] and s.sans_suivi == []
    assert [(n, r) for _, n, r in s.issues()] == [("avancer 2 m", "aborted"), ("avancer 2 m", "arrived")] and s.en_route()


@pytest.mark.parametrize("retard", [9.0, 10.5, 30.0])
def test_1_oublie_puis_lu_quand_meme_le_stop_qui_le_suit_l_arrete(scene, retard):
    """Régisseur figé, pas absent : il lit la demande, puis le « stop » parti derrière elle."""
    scene.occupe = 20.6 + retard
    scene.a(20.6, scene.dit, AVANCER)
    s = scene.jusqu_a(20.6 + retard + 0.3)
    assert s.pilote._state() == "off" and s.roule(20.6 + retard + 0.1) == []


@pytest.mark.parametrize("cible", [BANC, "p1"], ids=["aller_voir", "approcher"])
@pytest.mark.parametrize("go", [None, 22.5, 23.85])
def test_1_un_va_la_perdu_il_repart_go_de_david_compris(scene, cible, go):
    """Le « stop » de 23,9 s tombe sur sa route, et sur le go que David a donné entre-temps."""
    scene.personne = (0.0, 0.3)
    scene.jusqu_a(20.4)
    scene.sel.en_cours = None
    scene.a(20.65, setattr, scene, "perdus", 1)
    scene.a(20.7, lambda: scene.console("va_la", cible=cible))
    if go is not None:
        scene.a(go, scene.console, "go")
    s = scene.jusqu_a(100.0)
    assert [(t, m) for t, m in s.marche() if m != "go"][1:] == [(23.9, "stop")]
    assert s.marche()[-1] == (41.0, "go") and s.en_route()                                  # 17,1 s de silence


def test_1_un_va_la_perdu_en_plein_va_la_il_attend_le_go_de_david(scene):
    """Arrivé du premier, il l'aurait attendu : le « stop » du silence n'y change rien."""
    scene.objets["flaque"] = (scene.x + 7.0, 1.0)
    scene.a(20.5, va_la, scene)
    perd(scene, 22.0, lambda s: s.console("va_la", cible="flaque"))
    s = scene.jusqu_a(80.0)
    assert s.marche() == [(20.6, "aller_voir"), (22.1, "aller_voir"), (25.2, "stop")] and s.roule(25.5) == []
    s.console("go")
    assert s.jusqu_a(90.0).en_route()


def test_1_stop_impro_puis_deux_va_la_dont_un_perdu_aucun_depart_sans_go(scene):
    """STOP IMPRO en plein trajet, impro rallumée : un « va là » n'est pas un go. Didier repartait seul à 52,3 s."""
    scene.objets["flaque"] = (scene.x + 7.0, 1.0)
    propose(scene)
    scene.a(22.0, scene.impro, "off")
    scene.a(23.0, scene.impro, "on")
    scene.a(30.0, va_la, scene)
    perd(scene, 32.0, lambda s: s.console("va_la", cible="flaque"))
    s = scene.jusqu_a(120.0)
    assert [m for _, m in s.marche()] == ["aller_voir", "stop", "aller_voir", "aller_voir", "stop"] and s.roule(35.5) == []


def test_1_hors_seance_un_ordre_perdu_en_plein_geste_n_arme_aucune_reprise(scene):
    """Règle R2 : la fin d'un geste de David n'est pas un arrêt de Didier."""
    scene.a(20.1, scene.david, "rehearsal/cmd", "abort")
    scene.a(20.5, scene.dit, VOIR)
    perd(scene, 22.0, Scene.dit, TOURNER)
    s = scene.jusqu_a(80.0)
    assert s.marche() == [(20.51, "aller_voir"), (22.01, "tourner"), (25.1, "stop")] and s.sel.reprise is None


def test_1_un_va_la_perdu_le_go_de_david_lu_juste_avant_le_stop_n_est_pas_perdu(scene):
    """Arrivé d'un « va là », il attend son go. Il vient 0,1 s avant le « stop » du silence : l'état de la route ne le dit pas encore."""
    scene.retards["route_state", "selecteur"] = 0.2
    scene.a(20.5, va_la, scene)
    perd(scene, 40.0, va_la)
    scene.a(43.05, scene.console, "go")
    s = scene.jusqu_a(100.0)
    assert [m for _, m in s.marche()] == ["aller_voir", "aller_voir", "go", "stop", "go"] and s.en_route()


@pytest.mark.parametrize("fait, quand", [
    (("jeu/impro", "off"), 20.4), (("jeu/impro", "off"), 23.0), (("jeu/impro", "off"), 30.0),      # impro éteinte
    (("route", "off"), 23.0), (("route", "off"), 30.0), (("jeu/console", '{"cmd": "stop"}'), 23.0),
    (("jeu/console", '{"cmd": "stop"}'), 30.0)])
def test_1_un_va_la_perdu_sous_un_arret_de_david_ou_impro_eteinte_il_attend_un_go(scene, fait, quand):
    scene.a(quand, scene.david, *fait)
    perd(scene, 20.7, va_la)
    s = scene.jusqu_a(100.0)
    assert "go" not in [m for _, m in s.marche()] and s.roule(31.0) == [] and s.sel.reprise is None


def test_1_un_va_la_perdu_alors_qu_il_attendait_un_go_il_l_attend_toujours(scene):
    """STOP IMPRO en plein trajet, impro rallumée : arrêté sans reprise. Puis arrivé d'un « va là » : c'est à David de relancer."""
    propose(scene)
    scene.a(22.0, scene.impro, "off")
    scene.a(23.0, scene.impro, "on")
    perd(scene, 30.0, va_la)
    s = scene.jusqu_a(100.0)
    assert [m for _, m in s.marche()] == ["aller_voir", "stop", "aller_voir", "stop"] and s.roule(23.0) == []


def test_1_un_va_la_perdu_alors_qu_il_est_tenu_sur_sa_route_il_attend_toujours(scene):
    """STOP IMPRO avant que le trajet parte : la route reste « on », tenue à 0."""
    scene.retards["jeu/chat_move", "regisseur"] = 0.1
    scene.retards["route_goto", "pilote"] = 0.1
    propose(scene)
    scene.a(20.52, scene.impro, "off")
    scene.a(20.54, scene.impro, "on")
    scene.a(21.5, scene.david, "route", "on")
    perd(scene, 30.0, va_la)
    s = scene.jusqu_a(100.0)
    assert s.sel.route_state == "on" and s.roule(22.0) == []
    assert [m for _, m in s.marche()] == ["aller_voir", "stop", "aller_voir", "stop"]


# ================================================================ 9. sélecteur relancé pendant un trajet (T270)
@pytest.mark.parametrize("premier", [Scene.va_voir, lambda s: s.dit(VOIR)], ids=["invente", "de_david"])
def test_9_relance_pendant_un_trajet_un_seul_stop_puis_il_attend_un_go(scene, premier):
    scene.a(20.5, premier, scene)
    scene.a(25.0, scene.relancer_le_selecteur)
    s = scene.jusqu_a(100.0)
    assert [(t, m) for t, m in s.marche() if t > 25.0] == [(26.2, "stop")] and s.roule(26.4) == []
    assert s.sel.intention(s.t)["pourquoi"] == "il roulait vers un but qu'il ne connaît pas (relancé ?) : arrêté — dis go"
    s.console("go")
    assert s.jusqu_a(110.0).en_route()


@pytest.mark.parametrize("quand", [25.05, 25.5, 26.15])
@pytest.mark.parametrize("ordre", [AVANCER, TOURNER, VOIR])
def test_9_relance_puis_un_ordre_de_david_il_est_suivi_ou_arrete(scene, ordre, quand):
    scene.a(20.5, scene.dit, VOIR)
    scene.a(25.0, scene.relancer_le_selecteur, True)
    scene.a(quand, scene.dit, ordre)
    s = scene.jusqu_a(100.0)
    assert max(s.sans_suivi, default=0.0) <= 1.2 and s.pilote._state() != "goto"


def test_9_ni_une_halte_ni_une_lubie_ni_un_go_ne_sont_des_manoeuvres_inconnues(scene):
    """Halte et pivot de lubie plus longs qu'une seconde, le go de la page, « reviens » : aucun « stop » qu'il n'a pas décidé."""
    s = scene
    s.sel.bugs.inventaire = ()
    s.a(20.5, s.proposer)                                       # halte, puis geste
    s.a(60.0, s.console, "go")
    s.a(200.0, lambda: s.objets.update(banc=(s.x + 3.0, 3.0)))
    s.a(201.0, lambda: s.sel.sur_poi_event({"poi": BANC, "event": "enter"}, s.t))
    s.a(300.0, s.console, "reviens")
    s.jusqu_a(320.0)
    assert "tourner_vers" in [m for _, m in s.marche()] and "stop" not in [m for _, m in s.marche()] and s.en_route()


def test_9_l_etat_de_la_route_en_retard_sur_l_issue_n_est_pas_une_manoeuvre_inconnue(scene):
    scene.retards["route_state", "selecteur"] = 0.9
    propose(scene)
    s = scene.jusqu_a(80.0)
    assert [m for _, m in s.marche()] == ["aller_voir", "go"] and s.en_route()


# ================================================================ 10. pilote de route mort pendant un trajet (T160, T275)
@pytest.mark.parametrize("ordre", [None, VOIR, TOURNER, AVANCER], ids=["rien", "redemande", "tourne", "avance"])
@pytest.mark.parametrize("premier", [Scene.va_voir, lambda s: s.dit(VOIR)], ids=["invente", "de_david"])
@pytest.mark.parametrize("quand", [22.0, 24.0])
def test_10_pilote_mort_l_ordre_donne_autour_de_sa_mort_n_arme_aucun_depart(scene, premier, ordre, quand):
    """David redit ou change d'ordre, avant ou après la mort (23 s) : Didier repartait seul 85 s après. C'est à David de relancer."""
    scene.a(20.5, premier, scene)
    if ordre is not None:
        scene.a(quand, scene.dit, ordre)
    scene.a(23.0, scene.tuer_le_pilote)
    scene.a(26.0, scene.renaitre_le_pilote)
    s = scene.jusqu_a(27.0)
    assert s.sel.en_cours is None and s.sel.reprise is None
    s.jusqu_a(200.0)
    assert "go" not in [m for _, m in s.marche()] and s.roule(26.0) == []
    s.david("route", "on")
    s.a(203.0, s.console, "go")
    assert s.jusqu_a(210.0).en_route()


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
         + ["occupe"] * 3 + ["perdu", "lubie", "relance", "parole", "stop", "voix", "off", "on", "ignore", "eteint", "va_la"] + ["allume", "go"] * 4)


def suite_au_hasard(monkeypatch, tmp_path, graine, duree=600.0):
    """Des retards au hasard entre tous les topics, un régisseur parfois occupé, David et le scénariste au hasard.
    -> (plus long roulage sans suivi, planté sans raison, roulages malgré un STOP, une Route OFF ou la coupure, relancé par
    David à la fin, départs). `libre` : tenu par le TEST, faux dès que David l'a arrêté (stop, Route OFF, « ignore », STOP
    IMPRO), qu'un « va là » de la console est parti, que le régisseur s'est tu (T274), ou que le sélecteur est relancé (T270), jusqu'à son go."""
    h, s = random.Random(graine), Scene(monkeypatch, tmp_path)
    s.objets = {f"o{i}": (4.0 * i, (-1) ** i * 2.0) for i in range(1, 60)}
    for topic in ("jeu/chat_move", "route_goto", "route_state", "route_state_cause", "route_goto_result", "rehearsal/chat_move_reply",
                  "rehearsal/state", "route", "jeu/impro", "jeu/console"):
        for lecteur in ("pilote", "regisseur", "selecteur"):
            s.retards[topic, lecteur] = h.choice((0.005, 0.01, 0.05, 0.2))
    etat = {"libre": True, "off": False, "go": 0.0, "stop": None, "dit": 0.0, "relance": 0.0}
    malgre = []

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
            juger_le_stop()
            s.david("route", "on")
        libre = etat["libre"] and not s.va_la_parti
        etat.update(libre=libre or s.pilote._state() != "goto", off=False)     # pendant un trajet, il ne change rien (T267)
        s.va_la_parti = False
        s.a(s.t + 1.0, lambda: (juger_le_stop(), etat.update(dit=s.t), s.console("go")))

    def juger_le_stop():
        """Du STOP ou de la Route OFF de David, une fois lus, jusqu'à maintenant, il n'a pas roulé."""
        lu = next((t for t in s.stops_lus if etat["stop"] is not None and t >= etat["stop"]), None)
        if lu is not None:
            malgre.extend(s.roule(lu + 0.6))
        etat["stop"] = None

    def stop(geste, *args):
        arrete(geste, *args)
        if s.t > etat["dit"] + 0.3:     # croisé avec un « go » d'avant : leur heure les départage (T207), pas ce banc
            etat["stop"] = etat["stop"] or s.t

    def route_on():
        if etat["off"]:
            juger_le_stop()
        s.david("route", "on")
        etat.update(off=False)

    def relance():
        """Le temps qu'un nœud renaisse, le régisseur a lu le STOP de David et son état le redit ; une relance à la fois."""
        if s.t < etat["relance"] + 3.0 or (etat["stop"] is not None and all(t < etat["stop"] for t in s.stops_lus)):
            return
        etat["relance"] = s.t
        etat.update(libre=False)
        s.relancer_le_selecteur(impro=True)

    def occupe():
        """Plus de 1 s sans battre : le pilote de route coupe et attend David (T274). Sinon, ses messages tardent."""
        duree_s, s.bat, s.par_tour = h.choice((0.5, 3.2, 5.0)), h.choice((True, False)), h.choice((True, False))
        s.occupe = s.t + duree_s
        if duree_s > 1.0 and not s.bat:
            etat.update(libre=False)

    def arrete(geste, *args, **kw):
        etat.update(libre=False, off=etat["off"] or args == ("route", "off"))
        geste(*args, **kw)

    def coupure(auteur, topic, texte, publier=s.publier):
        """« muet » vaut un STOP de David, jugé de même."""
        publier(auteur, topic, texte)
        if (topic, texte) == ("route_state_cause", '"muet"'):
            stop(lambda: None)
    s.publier = coupure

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
        "occupe": occupe, "parole": lambda: s.sel.sur_parole("dis", s.t),
        "perdu": lambda: setattr(s, "perdus", 1), "relance": relance,
        "lubie": lambda: s.sel.sur_poi_event({"poi": proche(), "event": "enter"}, s.t),
        "stop": lambda: stop(s.console, "stop"), "voix": lambda: stop(s.dit, {"cmd": "stop", "origine": "david"}),
        "off": lambda: None if s.t < s.occupe else stop(s.david, "route", "off"),      # croisée avec un ordre pas encore lu : T265
        "on": route_on,
        "ignore": lambda: arrete(s.console, "ignore"), "eteint": lambda: arrete(s.impro, "off"), "allume": lambda: s.impro("on"),
        "va_la": lambda: s.console("va_la", cible=proche()), "go": go}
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
    # Loin de sa route après une suite d'étapes de David : jamais de reprise seule (S4-d). Un « on » croisé avec un ordre fait
    # croire au régisseur que David a coupé la route (T265).
    plante = etat["libre"] and not s.va_la_parti and not s.en_route() and s.sel.reprise is None and not s.sel.loin_de_sa_route \
        and not s.regisseur._off_by_david()
    juger_le_stop()
    # David remet la route puis dit go, et plus rien : il roule, et rien d'oublié ne l'arrête.
    s.david("route", "on")
    s.a(s.t + 3.0, s.console, "go")
    s.jusqu_a(duree + 260.0)
    relance = s.en_route() and "stop" not in [m for _, m in s.marche(duree + 200.0)]
    return max(s.sans_suivi, default=0.0), plante, malgre, relance, sum(m in ("aller_voir", "tourner") for _, m in s.marche())


@pytest.mark.parametrize("graine", range(8))
def test_au_hasard_rien_ne_roule_sans_suivi_et_il_n_est_jamais_plante(monkeypatch, tmp_path, graine):
    sans_suivi, plante, malgre, relance, departs = suite_au_hasard(monkeypatch, tmp_path, graine)
    # Sélecteur relancé : une seconde, un tick, et 0,2 s de retard dans chaque sens.
    assert sans_suivi <= 1.5 and not plante and malgre == [] and relance and departs >= 1
