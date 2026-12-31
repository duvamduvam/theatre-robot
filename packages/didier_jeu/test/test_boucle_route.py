"""Sélecteur, régisseur et pilote de route en BOUCLE FERMÉE (relecture adverse du 30/12) [sécurité] : les trois vraies
classes, un bus à retards, une horloge simulée. Rien n'est rejoué à la main : seuls les gestes de David entrent.

Dans un topic l'ordre tient ; entre deux topics, non (`retards` : (topic, lecteur) -> s). Instants et ordres en dur.

Mutations contrôlées (30/12), chacune vue rouge :
  1. cause ignorée ; effacée par une Route ON lue ; jamais effacée ; la première, ancienne, prise pour neuve ;
  2. sortie de 0 tue, ou exigée strictement au-dessus d'un cran ; bruit du boîtier dit ;
  3. dernier ordre `route` ignoré ; refus étendu au GO de la console ; verrou « voix » remplacé ;
  4. réarmement route « on » ; plus aucun réarmement."""
import heapq
import itertools
import json
import math
import pathlib
import types

import pytest
import yaml

from conftest import MONO, SEQUENCES
from didier_jeu import repertoire
from test_bug import repos
from test_geste import PIVOT, codes, ordres, proposer
from theatre_contrats.chat_move import Dates

TRACE = {"name": "essai", "waypoints": [[0.0, 0.0], [200.0, 0.0]], "pois": []}
TICK, LATENCE = 0.1, 0.01
RETARDS = [0.05, 0.2, 0.55, 0.7]


class Texte(str):
    """Un message sur le bus, avec ses heures (T207) : `emis`, puis `arrive`, même s'il est lu plus tard."""
    emis = arrive = None
    anim = False

    @property
    def dates(self):
        return Dates(*(None if t is None else 1.7e9 + t for t in (self.emis, self.arrive)))

    @property
    def infos(self):
        return {c: int(t * 1e9) for c, t in zip(("source_timestamp", "received_timestamp"), self.dates) if t is not None}


class Boucle:
    """David parle par `david(topic, texte)`. `partis` : [(t, auteur, topic, texte)] ; `vitesses` : [(t, m/s, rad/s)]."""

    def __init__(self, monkeypatch, tmp_path, curseur_du_launch=0.5):
        for dossier in ("tests/factices", "packages/didier_corps_sur"):     # le second : importé par le régisseur
            monkeypatch.syspath_prepend(f"{MONO}/{dossier}")
        import rclpy_factice
        self.t, self.retards, self.partis, self.vitesses = 0.0, {}, [], []
        self.message, self._n, self._file, self._dernier = rclpy_factice.StringTime, itertools.count(), [], {}
        self.x = 0.0
        self.horloge_david = 0.0        # écart de l'horloge de sa page ou de sa télécommande
        (tmp_path / "route.yaml").write_text(yaml.safe_dump(TRACE), encoding="utf-8")
        (tmp_path / "scenario.yaml").write_text(yaml.safe_dump(
            {"name": "essai", "seed": 0, "duration_s": 3000, "faults": []}), encoding="utf-8")
        self.banc = rclpy_factice.installer(monkeypatch)
        monkeypatch.setenv("ROS_DOMAIN_ID", "43")       # la simulation ; le banc pose 42
        self.banc.parametres.update({
            "scenario_file": str(tmp_path / "scenario.yaml"), "route_file": str(tmp_path / "route.yaml"),
            "journal_dir": str(tmp_path / "journal"), "speed": curseur_du_launch,
            "corps_sur_config": str(pathlib.Path(MONO) / "machines" / "sim" / "robot" / "corps_sur.yaml")})
        self.director_node = self.banc.importer("didier_rehearsal.director_node")
        monkeypatch.setattr(self.director_node, "time", types.SimpleNamespace(
            monotonic=lambda: self.t, time=lambda: 1.7e9 + self.t))
        monkeypatch.setattr(self.director_node, "find_pids", lambda _nom: [])
        pilote = self.banc.importer("didier_rehearsal.route_driver_node")
        monkeypatch.setattr(pilote, "_now_ms", lambda: int(round(self.t * 1000)))
        self.noeuds = {"pilote": pilote.RouteDriverNode(), "regisseur": self.director_node.DirectorNode()}
        self.lus = {}
        self._nouveau_selecteur()
        self.david("rehearsal/cmd", "start")
        self.david("route", "on")

    def _nouveau_selecteur(self, impro=True):
        self.sel = repos(allume=impro)
        self.sel.gestes.references = lambda: repertoire.references(SEQUENCES)
        self.sel.bugs.inventaire, self.sel.pools = (), {}       # rien de lui-même : seul le geste proposé l'arrête

    def relancer_le_selecteur(self, impro=False, latches=("rehearsal/state", "route_state_cause", "route_state")):
        """Un neuf, qui relit les topics latchés ; l'impro est éteinte au démarrage."""
        self._nouveau_selecteur(impro)
        vars(self).pop("_au_selecteur", None)   # tuer_le_selecteur
        self.sel.bugs.etat_vu = False           # `repos` lui a dit une séance : le premier état est celui du régisseur (T194)
        self.sel.route_state = None             # … et un état de la route
        for topic in latches:
            t, texte = self.de("regisseur" if topic == "rehearsal/state" else "pilote", topic)[-1]
            message = Texte(texte)
            message.emis, message.arrive = t, self.t
            self._au_selecteur(topic, message)

    # ------------------------------------------------------------ le bus
    def publier(self, auteur, topic, texte):
        self.partis.append((round(self.t, 3), auteur, topic, texte))
        for lecteur in ("pilote", "regisseur", "selecteur"):
            t = max(self.t + self.retards.get((topic, lecteur), LATENCE), self._dernier.get((topic, lecteur), 0.0))
            self._dernier[topic, lecteur] = t
            message = Texte(texte)
            message.anim = getattr(texte, "anim", False)
            message.emis, message.arrive = self.t + (self.horloge_david if auteur == "david" else 0.0), t
            heapq.heappush(self._file, (t, next(self._n), self._livrer, (lecteur, topic, message)))

    def david(self, topic, texte):
        self.publier("david", topic, texte)

    def a(self, t, geste, *args):
        heapq.heappush(self._file, (t, next(self._n), geste, args))

    def _livrer(self, lecteur, topic, texte):
        if lecteur == "selecteur":
            self._au_selecteur(topic, texte)
        elif topic in self.noeuds[lecteur].abonnements:
            infos = [texte.infos] if lecteur == "regisseur" and topic in (
                "route", "jeu/chat_move", "rehearsal/chat_move", "jeu/console", "route_state_cause", "route_state") else []
            self.noeuds[lecteur].abonnements[topic].rappel(self.message(msg=texte, anim=texte.anim), *infos)

    def _au_selecteur(self, topic, texte):
        """Les mêmes lectures que jeu_node."""
        s, t = self.sel, self.t
        if topic == "route":
            (s.sur_route_off if texte == "off" else s.sur_route_on)(t)
        elif topic == "route_state":
            s.sur_route_state(texte, t)
        elif topic == "animation_state":
            s.sur_animation_state(texte, t)
        elif topic == "jeu/console":
            s.sur_console(json.loads(texte), t, texte.dates)
        elif topic == "rehearsal/chat_move":
            s.sur_chat_move_bouche(json.loads(texte), t, texte.dates)
        elif topic == "route_state_cause":
            s.sur_route_cause(json.loads(texte), t, texte.dates)
        else:
            rappel = {"rehearsal/state": s.sur_seance,
                      "route_goto_result": s.sur_goto_result, "rehearsal/chat_move_reply": s.sur_move_reply}.get(topic)
            if rappel is not None:
                rappel(json.loads(texte), t)

    def _ramasser(self):
        for nom, noeud in self.noeuds.items():
            for topic, pub in noeud.publishers.items():
                deja = self.lus.get((nom, topic), 0)
                self.lus[nom, topic] = len(pub.messages)
                for m in pub.messages[deja:]:
                    if topic == "cmd_vel_follow":
                        self.vitesses.append((round(self.t, 3), m.linear.x, m.angular.z))
                    else:
                        texte = Texte(m.msg)
                        texte.anim = m.anim
                        self.publier(nom, topic, texte)
        for sortie in self.sel.vider_sorties():
            if sortie[0] == "chat_move":
                self.publier("selecteur", "jeu/chat_move", json.dumps(sortie[1]))
            elif sortie[0] == "chat_move_reply":
                self.partis.append((round(self.t, 3), "selecteur", "reponse", sortie[1]))
            elif sortie[0] == "animation":      # animations_node : dit en scène, puis finie
                self.a(self.t + 0.05, self.publier, "animations", "animation_state", "geste-libre" if sortie[1] else "")
                if sortie[1]:
                    self.a(self.t + 3.0, self.publier, "animations", "animation_state", "")

    def _battre(self):
        """Le battement du régisseur : vivant, et pas occupé (T274)."""
        rappel = self.noeuds["pilote"].abonnements.get("rehearsal/heartbeat")
        if rappel is not None and "rehearsal/heartbeat" in self.noeuds["regisseur"].publishers and (
                self.t >= getattr(self, "occupe", 0.0) or self.bat):
            rappel.rappel(self.message(msg="1"))

    def tuer_le_regisseur(self):
        """Plus rien n'est lu ni publié."""
        self.noeuds["regisseur"] = types.SimpleNamespace(
            abonnements={"ground_truth/odom": types.SimpleNamespace(rappel=lambda _: None)}, publishers={},
            _tick=lambda: None, goto_policy=types.SimpleNamespace(_pivot_lubie=False))

    def renaitre_le_regisseur(self, latches=("route_speed_state", "route_state_cause", "route_state")):
        """Un neuf, qui relit les topics latchés du pilote, dans cet ordre."""
        self.noeuds["regisseur"] = self.director_node.DirectorNode()
        self.lus = {cle: n for cle, n in self.lus.items() if cle[0] != "regisseur"}
        for topic in latches:
            t, texte = self.de("pilote", topic)[-1]
            message = Texte(texte)
            message.emis, message.arrive = t, self.t        # latché : reçu à la naissance
            self._livrer("regisseur", topic, message)

    def _tic(self):
        """10 Hz : l'odométrie du pilote, puis les trois minuteries."""
        v, w = self.vitesses[-1][1:] if self.vitesses else (0.0, 0.0)
        self.x += v * TICK
        self.sel.bugs.mesurer(abs(v), abs(w), self.t, v)
        pose = types.SimpleNamespace(position=types.SimpleNamespace(x=self.x, y=0.0, z=0.0),
                                     orientation=types.SimpleNamespace(x=0.0, y=0.0, z=0.0, w=1.0))
        self._battre()
        for noeud in self.noeuds.values():
            noeud.abonnements["ground_truth/odom"].rappel(
                types.SimpleNamespace(pose=types.SimpleNamespace(pose=pose)))
            noeud._tick()
        self.sel.tick(self.t)

    def jusqu_a(self, fin):
        while True:
            tic = round((math.floor(self.t / TICK + 1e-6) + 1) * TICK, 3)
            if self._file and self._file[0][0] <= min(tic, fin):
                t, _, geste, args = heapq.heappop(self._file)
                self.t = max(self.t, t)
                geste(*args)
            elif tic <= fin:
                self.t = tic
                self._tic()
            else:
                self.t = fin
                return self
            self._ramasser()

    # ------------------------------------------------------------ ce qu'on regarde
    def de(self, auteur, topic, depuis=0.0):
        return [(t, x) for t, a, s, x in self.partis if (a, s) == (auteur, topic) and t >= depuis]

    def marche(self, depuis=0.0):
        return [(t, json.loads(x)["cmd"]) for t, x in self.de("selecteur", "jeu/chat_move", depuis)]

    def roule(self, depuis):
        return [t for t, v, w in self.vitesses if t >= depuis and (v, w) != (0.0, 0.0)]

    @property
    def regisseur(self):
        return self.noeuds["regisseur"]

    @property
    def pilote(self):
        return self.noeuds["pilote"]

    def proposer(self):
        self.sel.sur_proposition(json.dumps({"n": 7, "quoi": "jouer", "geste": PIVOT, "cible": None,
                                             "pourquoi": "il s'ennuie"}), self.t)


# Un geste qui pivote, proposé à 20,0 s : halte, geste, puis la reprise de Didier part toute seule à T_GO.
T_GO = 37.1


@pytest.fixture
def boucle(monkeypatch, tmp_path):
    b = Boucle(monkeypatch, tmp_path)
    b.a(20.0, b.proposer)
    return b


def test_temoin_il_s_arrete_pivote_et_repart(boucle):
    b = boucle.jusqu_a(45.0)
    assert b.marche(20.0) == [(20.0, "halte"), (T_GO, "go")]
    assert b.de("regisseur", "route") == [(37.11, "on")] and b.pilote._state() == "on" and b.roule(44.0)
    assert b.roule(20.2) and min(b.roule(20.2)) > T_GO


# ================================================================ 1. Route OFF connue par sa seule cause
@pytest.mark.parametrize("retard", RETARDS)
def test_le_go_de_la_reprise_ne_part_pas_contre_une_route_off_lue_par_sa_cause(boucle, retard):
    """David coupe 15 ms avant la reprise : le sélecteur n'en sait rien, le régisseur n'a lu que la cause."""
    b = boucle
    b.retards.update({(topic, lecteur): retard for topic in ("route", "route_state") for lecteur in ("regisseur", "selecteur")})
    b.retards["route_state_cause", "selecteur"] = retard
    b.a(T_GO - 0.015, b.david, "route", "off")
    b.jusqu_a(80.0)
    assert b.marche(30.0) == [(T_GO, "go")]                     # il est bien parti, trop tard
    assert b.de("regisseur", "route") == [] and b.pilote._state() == "off" and b.roule(37.0) == []
    b.david("route", "on")                                      # et rien n'est planté
    b.jusqu_a(90.0)
    assert b.pilote._state() == "on" and b.roule(89.0)


@pytest.mark.parametrize("retard", [0.55, 0.7])
def test_une_route_on_lue_avant_l_off_qui_la_suit_ne_rend_pas_la_reprise(boucle, retard):
    """David remet la route puis la coupe 0,3 s après. Le régisseur lit la cause, puis l'ordre « on » : l'« off » le
    suit de 0,3 s, et le go de la reprise tombe entre les deux."""
    b = boucle
    b.retards.update({("route", "regisseur"): retard, ("route_state", "regisseur"): retard + 0.3})
    b.retards.update({(topic, "selecteur"): 1.5 for topic in ("route", "route_state", "route_state_cause")})
    b.a(T_GO - retard - 0.1, b.david, "route", "on")
    b.a(T_GO - retard + 0.2, b.david, "route", "off")
    b.jusqu_a(80.0)
    assert b.marche(30.0) == [(T_GO, "go")] and b.de("regisseur", "route") == []
    assert b.pilote._state() == "off" and b.roule(T_GO) == []


def test_une_cause_ancienne_ne_bloque_pas_la_reprise(boucle):
    """OFF puis ON bien avant la halte : la cause latchée dit encore « cmd »."""
    b = boucle
    b.a(10.0, b.david, "route", "off")
    b.a(12.0, b.david, "route", "on")
    b.jusqu_a(45.0)
    assert b.regisseur.reenable.cause == "cmd"
    assert b.de("regisseur", "route") == [(37.11, "on")] and b.pilote._state() == "on"


def test_apres_une_route_off_puis_on_la_halte_suivante_reprend(boucle):
    """La cause lue à l'arrêt tombe avec la manœuvre suivante."""
    b = boucle
    b.a(30.0, b.david, "route", "off")
    b.a(40.0, b.david, "route", "on")
    b.a(200.0, b.proposer)
    b.jusqu_a(260.0)
    assert [m for _, m in b.marche(20.0)] == ["halte", "halte", "go"]
    assert [m for _, m in b.de("regisseur", "route")] == ["on"] and b.pilote._state() == "on"


def test_regisseur_relance_une_vieille_cause_ne_bloque_pas(boucle):
    """Il renaît pendant que Didier est arrivé : les latchés lui redisent « cmd » (ancien) et « arrived »."""
    b = boucle
    b.a(10.0, b.david, "route", "off")
    b.a(12.0, b.david, "route", "on")
    b.jusqu_a(30.0)
    b.renaitre_le_regisseur()
    b.david("rehearsal/cmd", "start")
    b.jusqu_a(45.0)
    assert b.de("regisseur", "route") == [(37.11, "on")] and b.pilote._state() == "on"


# ================================================================ 2. le curseur quitte 0
@pytest.mark.parametrize("launch, valeurs, dites", [
    (0.5, ["0", "0.05"], [0.0, 0.05]), (0.5, ["0", "0.05", "0", "0.1"], [0.0, 0.05, 0.0, 0.1]),
    (0.0, ["0.05"], [0.05]), (0.5, ["0", "0.01", "0.049", "0"], [0.0]),         # bruit du boîtier : son 0 tient
    (0.5, ["0.55", "0.5"], []), (0.5, ["0", "0.05", "0.1"], [0.0, 0.05]),       # ailleurs, le seuil n'a pas bougé
])
def test_toute_sortie_de_0_d_un_cran_est_dite(monkeypatch, tmp_path, launch, valeurs, dites):
    b = Boucle(monkeypatch, tmp_path, curseur_du_launch=launch)
    for i, v in enumerate(valeurs):
        b.a(1.0 + i, b.david, "route_speed", v)
    b.jusqu_a(10.0)
    reponses = [json.loads(x) for _, x in b.de("regisseur", "rehearsal/chat_move_reply")]
    assert [r["valeur"] for r in reponses if r["demande"] == {"cmd": "curseur", "origine": "david"}] == dites
    assert b.sel.bugs.curseur_a_zero is (bool(dites) and dites[-1] == 0.0)


def test_curseur_a_0_puis_d_un_cran_il_reprend_sa_route(boucle):
    """Arrivé à 0,05, le curseur revenu à 0,05 n'est pas un geste pour le régisseur (fader_rejoins) : seule la reprise
    du sélecteur le relance, et elle attendait pour toujours un curseur déjà remonté."""
    b = boucle
    b.a(1.0, b.david, "route_speed", "0.05")
    b.a(30.0, b.david, "route_speed", "0")
    b.a(60.0, b.david, "route_speed", "0.05")
    b.jusqu_a(59.9)
    assert b.marche(21.0) == [] and b.roule(21.0) == []
    b.jusqu_a(70.0)
    assert b.marche(21.0) == [(60.1, "go")] and b.pilote._state() == "on" and b.roule(69.0)


def test_curseur_remonte_d_un_cran_la_halte_suivante_reprend_aussi(boucle):
    """Relancé par le curseur lui-même : le sélecteur ne doit pas garder « à 0 » pour la suite."""
    b = boucle
    b.a(30.0, b.david, "route_speed", "0")
    b.a(60.0, b.david, "route_speed", "0.05")
    b.a(200.0, b.proposer)
    b.jusqu_a(240.0)
    assert [m for _, m in b.marche(20.0)] == ["halte", "halte", "go"] and b.pilote._state() == "on"


# ================================================================ 3. un « go » DIT ne lève jamais une Route OFF
def dire(b, cmd):
    b.david("rehearsal/chat_move", json.dumps({"cmd": cmd, "origine": "david"}))


def console(b, cmd):
    b.david("jeu/console", json.dumps({"cmd": cmd}))


def pivote(b):
    """Un geste proposé maintenant pivoterait-il ?"""
    b.sel.bugs.mesurer(0.0, 0.0, b.t)
    sorties = proposer(b.sel, PIVOT, t=b.t)
    return bool(ordres(sorties)) or codes(sorties) != [(7, "corps")]


def test_stop_dit_route_off_puis_go_dit_refuse_et_rien_ne_pivote(monkeypatch, tmp_path):
    b = Boucle(monkeypatch, tmp_path)
    for t, geste, *args in [(5.0, dire, b, "stop"), (10.0, b.david, "route", "off"), (20.0, dire, b, "go")]:
        b.a(t, geste, *args)
    b.jusqu_a(40.0)
    assert [(r["effect"], r["reason"], r.get("verrou")) for _, r in b.de("selecteur", "reponse")] == [
        ("accepted", None, None), ("dropped", "arrete", "route")]
    assert b.sel.verrou == "voix" and b.marche() == [(5.01, "stop")] and not pivote(b)
    # Route ON : le « stop » dit garde le sien, la vitesse reste à 0 ; un « go » dit lève tout.
    b.david("route", "on")
    b.jusqu_a(50.0)
    assert b.sel.verrou == "voix" and b.pilote._state() == "on" and b.roule(6.0) == []
    dire(b, "go")
    b.jusqu_a(60.0)
    assert b.sel.verrou is None and b.pilote._state() == "on" and b.roule(59.0)


@pytest.mark.parametrize("relance", [None, ("rehearsal/state", "route_state_cause", "route_state"),
                                     ("route_state_cause", "route_state", "rehearsal/state")])
def test_stop_dit_sous_une_route_off_survit_a_la_route_on(monkeypatch, tmp_path, relance):
    """T276 : même résultat que « stop » puis Route OFF. Route remise, il reste arrêté et refuse un déplacement ;
    un sélecteur relancé avant la Route ON retrouve le « stop » chez le régisseur."""
    b = Boucle(monkeypatch, tmp_path)
    for t, geste, *args in [(5.0, b.david, "route", "off"), (10.0, dire, b, "stop"), (15.0, dire, b, "go")]:
        b.a(t, geste, *args)
    if relance:
        b.a(12.0, b.relancer_le_selecteur, True, relance)      # le « go » dit après reste refusé : la route est coupée
    b.a(20.0, b.david, "route", "on")
    b.jusqu_a(30.0)
    assert [(r["reason"], r.get("verrou")) for _, r in b.de("selecteur", "reponse")] == [(None, None), ("arrete", "route")]
    assert b.sel.verrou == "voix" and b.pilote._state() == "on" and b.roule(6.0) == [] and not pivote(b)
    dire(b, "go")
    b.jusqu_a(40.0)
    assert b.sel.verrou is None and b.roule(39.0)


def test_stop_puis_relance_une_vieille_route_off_ne_bloque_pas_le_go_dit(monkeypatch, tmp_path):
    """La cause « cmd » est retenue pour toujours : route remise depuis, elle ne refuse plus rien."""
    b = Boucle(monkeypatch, tmp_path)
    for t, geste, *args in [(5.0, b.david, "route", "off"), (8.0, b.david, "route", "on"), (12.0, dire, b, "stop"),
                            (15.0, b.relancer_le_selecteur, True), (20.0, dire, b, "go")]:
        b.a(t, geste, *args)
    b.jusqu_a(30.0)
    assert b.sel.verrou is None and b.roule(29.0)


def test_route_remise_un_pilote_relance_ensuite_ne_refuse_pas_le_go_dit(monkeypatch, tmp_path):
    """La Route OFF de David est finie dès sa Route ON : la route perdue plus tard n'est pas la sienne."""
    b = Boucle(monkeypatch, tmp_path)
    b.a(5.0, b.david, "route", "off")
    b.a(8.0, b.david, "route", "on")
    b.jusqu_a(10.0)
    b.sel._ordre_route = None
    b.sel.sur_route_state("off", 10.1)
    assert b.sel.relayer_go("david", "bouche", 10.2) is None


def test_stop_dit_sous_une_route_off_connue_par_sa_cause_seule(monkeypatch, tmp_path):
    """L'ordre `route` perdu : la cause suffit à refuser un « go » dit tant que la route est coupée."""
    b = Boucle(monkeypatch, tmp_path)
    lire = b._au_selecteur
    b._au_selecteur = lambda topic, texte: None if topic == "route" else lire(topic, texte)
    for t, geste, *args in [(5.0, b.david, "route", "off"), (10.0, dire, b, "stop"), (15.0, dire, b, "go")]:
        b.a(t, geste, *args)
    b.jusqu_a(18.0)
    assert b.sel.verrou == "voix" and not pivote(b)
    b.david("route", "on")
    b.jusqu_a(25.0)
    dire(b, "go")
    b.jusqu_a(35.0)
    assert b.sel.verrou is None and b.roule(34.0)


def test_le_go_de_la_console_garde_son_effet_sous_une_route_off(monkeypatch, tmp_path):
    """Inchangé (T257) : il lève le verrou du sélecteur ; le régisseur, lui, refuse de rouler."""
    b = Boucle(monkeypatch, tmp_path)
    for t, geste, *args in [(5.0, dire, b, "stop"), (10.0, b.david, "route", "off"), (20.0, console, b, "go")]:
        b.a(t, geste, *args)
    b.jusqu_a(30.0)
    assert b.sel.verrou is None and b.marche() == [(5.01, "stop"), (20.01, "go")]
    assert b.de("regisseur", "route") == [] and b.pilote._state() == "off" and b.roule(6.0) == []


def test_stop_de_la_console_puis_route_off_le_refus_nomme_la_console(monkeypatch, tmp_path):
    b = Boucle(monkeypatch, tmp_path)
    for t, geste, *args in [(5.0, console, b, "stop"), (10.0, b.david, "route", "off"), (20.0, dire, b, "go")]:
        b.a(t, geste, *args)
    b.jusqu_a(30.0)
    assert [r.get("verrou") for _, r in b.de("selecteur", "reponse")] == ["console"] and b.sel.verrou == "console"


# ================================================================ 4. halte arrivée en retard
def test_halte_en_retard_lue_quand_il_roule_deja_n_arme_rien(boucle):
    """Pilote figé plus de 3 s : la halte est abandonnée. David remet la route pendant qu'elle s'exécute enfin, et
    l'issue est lue la dernière : il roule, rien n'est à reprendre, et la halte suivante reste permise."""
    b = boucle
    b.retards.update({("route_goto", "pilote"): 5.0, ("route_goto_result", "selecteur"): 1.0})
    b.a(25.4, b.david, "route", "on")
    b.jusqu_a(27.0)
    assert [json.loads(x)["result"] for _, x in b.de("pilote", "route_goto_result")] == ["arrived"]
    assert b.pilote._state() == "on" and b.sel.route_state == "on" and b.sel.reprise is None and b.roule(26.9)
    b.retards.clear()
    b.a(200.0, b.proposer)
    b.jusqu_a(240.0)
    assert [m for _, m in b.marche(20.0)] == ["halte", "halte", "go"] and b.pilote._state() == "on"


def test_halte_en_retard_sans_route_on_il_repart_seul(boucle):
    b = boucle
    b.retards["route_goto", "pilote"] = 5.0
    b.jusqu_a(27.0)
    assert b.pilote._state() == "arrived" and b.sel.reprise is not None
    b.jusqu_a(70.0)
    assert [m for _, m in b.marche(20.0)] == ["halte", "go"] and b.pilote._state() == "on"
