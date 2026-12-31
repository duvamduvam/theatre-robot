"""Nœud `person_follower` (spec-suiveur-sim.md §3) avec rclpy SIMULÉ : qui a le droit de le lancer,
tout ce qui le coupe, l'état qu'il publie. La conduite elle-même est gravée par test_follow_control.py.

Le suiveur et route_driver publient sur le MÊME topic roues (cmd_vel_follow) : ces tests gravent
qu'ils n'y sont jamais ensemble, et qu'un STOP ne se défait que par un nouveau `follow on`.
Contrôlé par mutation (une par règle du §3 et du §3 bis, rapportées dans la PR).
La première boîte retenue est celle d'APRÈS la désignation, faite au premier tick : il roule au deuxième.
"""
import ast
import json
import math
import time
import types
from pathlib import Path

import pytest
import rclpy_factice


def _resume(msg):
    if isinstance(msg, rclpy_factice.Twist):
        return (round(msg.linear.x, 6), round(msg.angular.z, 6))
    return msg.msg


@pytest.fixture
def suiveur(monkeypatch):
    banc = rclpy_factice.installer(monkeypatch)
    banc.resume_publie = _resume
    monkeypatch.setenv("ROS_DOMAIN_ID", "43")
    module = banc.importer("didier_core.nodes.person_follower_node")
    horloge = {"ms": 0}
    monkeypatch.setattr(module, "_now_ms", lambda: horloge["ms"])
    noeud = module.PersonFollowerNode()
    noeud.horloge = horloge
    _recevoir(noeud, "camera_source_state", "gazebo")    # une sim normale ; brut et latché, comme person_tracker
    return noeud


def _recevoir(noeud, topic, texte, il_y_a_s=0.0):
    infos = [{"received_timestamp": int((time.time() - il_y_a_s) * 1e9)}] if topic == "follow" else []
    noeud.abonnements[topic].rappel(rclpy_factice.StringTime(msg=texte), *infos)


def _personne_loin(noeud):
    """Personne au centre, loin (hauteur 0,35, cible 0,55), sûre : tout droit, 0,25 m/s au plus."""
    noeud.abonnements["vision/person_box"].rappel(
        types.SimpleNamespace(point=types.SimpleNamespace(x=0.0, y=0.35, z=0.9)))


def _placer(noeud, degres=0.0, distance=6.0):
    """Didier en (0, 0), cap 0 ; David à 6 m (hauteur 0,35), `degres` à sa gauche. Les deux positions sont fraîches."""
    pose = types.SimpleNamespace(position=types.SimpleNamespace(x=0.0, y=0.0),
                                 orientation=types.SimpleNamespace(z=0.0, w=1.0))
    noeud.abonnements["ground_truth/odom"].rappel(types.SimpleNamespace(pose=types.SimpleNamespace(pose=pose)))
    x, y = distance * math.cos(math.radians(degres)), distance * math.sin(math.radians(degres))
    _recevoir(noeud, "scene/partenaire", json.dumps({"x": x, "y": y, "repere": "monde", "t_ms": 0}))


def _tick(noeud, n=1, degres=0.0):
    for _ in range(n):
        noeud.horloge["ms"] += 100
        _placer(noeud, degres)
        _personne_loin(noeud)
        noeud._on_tick()


def _roues(noeud):
    return [p for t, p in noeud.publies if t == "cmd_vel_follow"]


def _etats(noeud):
    return [p for t, p in noeud.publies if t == "follow_state"]


ARME = '{"etat": "ARME", "cause": "", "zone": "LIBRE"}'


def _attendre(noeud, ms):
    """Le temps passe, David dans l'axe, personne en vue."""
    for _ in range(ms // 100):
        noeud.horloge["ms"] += 100
        _placer(noeud)
        noeud._on_tick()


def _en_suivi(noeud, route="off"):
    _recevoir(noeud, "corps_sur/etat", ARME)
    _recevoir(noeud, "route_state", route)
    _recevoir(noeud, "follow", '"on"')
    _tick(noeud, 3)
    assert _roues(noeud) == [(0.05, 0.0), (0.1, 0.0)]      # témoin : il roule
    assert _etats(noeud) == ["off", "on"]
    noeud.publies.clear()


def test_demarre_desactive_etat_off_latche_et_roues_muettes(suiveur):
    _recevoir(suiveur, "corps_sur/etat", ARME)
    _recevoir(suiveur, "route_state", "off")
    _tick(suiveur, 3)
    assert _roues(suiveur) == []
    assert _etats(suiveur) == ["off"]
    assert "enabled" not in suiveur.params                  # aucun réglage ne le démarre
    qos = suiveur.publishers["follow_state"].qos
    assert (qos.depth, qos.durability) == (1, "TRANSIENT_LOCAL")
    for topic in ("route_state", "corps_sur/etat", "camera_source_state"):         # sinon l'état d'avant son démarrage est perdu
        qos = suiveur.abonnements[topic].qos
        assert (qos.depth, qos.durability) == (1, "TRANSIENT_LOCAL")


@pytest.mark.parametrize("topic", ["follow", "jeu/console", "rehearsal/chat_move", "rehearsal/cmd", "scene/partenaire"])
def test_les_ordres_sont_volatils(suiveur, topic):
    """Publieurs volatils : un abonné latché ne recevrait AUCUN de leurs messages, STOP compris. L'entier
    10 est le profil volatile de rclpy, profondeur 10."""
    assert suiveur.abonnements[topic].qos == 10


@pytest.mark.parametrize("topic", ["vision/person_box", "ground_truth/odom"])
def test_les_mesures_sont_volatiles_la_derniere_seule(suiveur, topic):
    """T307 : une file en retard ferait passer une vieille mesure pour fraîche."""
    assert suiveur.abonnements[topic].qos == 1


@pytest.mark.parametrize("domaine", ["42", "0", "", "043", None])
def test_refuse_de_demarrer_hors_du_domaine_43(monkeypatch, domaine):
    banc = rclpy_factice.installer(monkeypatch)
    if domaine is None:
        monkeypatch.delenv("ROS_DOMAIN_ID")
    else:
        monkeypatch.setenv("ROS_DOMAIN_ID", domaine)
    module = banc.importer("didier_core.nodes.person_follower_node")
    with pytest.raises(RuntimeError, match="simulation = 43 seulement"):
        module.PersonFollowerNode()
    assert banc.noeuds == []                                # rien créé, donc rien publié


@pytest.mark.parametrize("route", ["off", "arrived"])
def test_follow_on_accepte_quand_la_route_ne_conduit_pas(suiveur, route):
    _en_suivi(suiveur, route)


def _en_attente(noeud, route="on"):
    _recevoir(noeud, "corps_sur/etat", ARME)
    if route is not None:
        _recevoir(noeud, "route_state", route)
    _recevoir(noeud, "follow", '"on"')
    assert _etats(noeud) == ["off", "attente"]
    noeud.publies.clear()


@pytest.mark.parametrize("libre", ["off", "arrived"])
@pytest.mark.parametrize("route", ["on", "goto", None, "inconnu"])
def test_follow_on_attend_que_la_route_soit_coupee(suiveur, route, libre):
    _en_attente(suiveur, route)
    _tick(suiveur, 49)                                      # 4,9 s, personne en vue tout du long
    _recevoir(suiveur, "route_state", "goto")               # toujours pas coupée : l'attente tient
    assert suiveur.publies == []
    _recevoir(suiveur, "route_state", libre)
    _tick(suiveur, 3)
    assert _roues(suiveur) == [(0.05, 0.0), (0.1, 0.0)]
    assert _etats(suiveur) == ["on"]


def test_la_demande_tombe_apres_5_s_et_une_repetition_ne_la_prolonge_pas(suiveur):
    _en_attente(suiveur)
    _tick(suiveur, 30)
    _recevoir(suiveur, "follow", '"on"')
    _tick(suiveur, 20)
    assert suiveur.publies == []                            # 5,0 s : elle attend encore
    _tick(suiveur)
    assert _etats(suiveur) == ["off"]                       # 5,1 s
    _recevoir(suiveur, "route_state", "off")
    _tick(suiveur, 5)
    assert _roues(suiveur) == []
    assert _etats(suiveur) == ["off"]


def test_route_coupee_trop_tard_entre_deux_tics_ne_demarre_rien(suiveur):
    _en_attente(suiveur)
    suiveur.horloge["ms"] += 5001
    _recevoir(suiveur, "route_state", "off")
    _tick(suiveur, 3)
    assert _roues(suiveur) == []
    assert _etats(suiveur) == ["off"]


VERROU = '{"etat": "VERROU", "cause": "e_stop", "zone": "ARRET"}'
PAS_ARME = [VERROU, '{"etat": "DEMARRAGE", "cause": "capteur_absent"}', '{"etat": "autre"}', "pas du json"]


@pytest.mark.parametrize("corps", [None, *PAS_ARME])
def test_corps_sur_pas_arme_ou_inconnu_refuse_et_rearmer_ne_relance_rien(suiveur, corps):
    if corps is not None:
        _recevoir(suiveur, "corps_sur/etat", corps)
    _recevoir(suiveur, "route_state", "off")
    _recevoir(suiveur, "follow", '"on"')
    assert [n for n, _ in suiveur.journal.lignes].count("warning") == 1
    _recevoir(suiveur, "corps_sur/etat", ARME)
    _tick(suiveur, 3)
    assert _roues(suiveur) == []
    assert _etats(suiveur) == ["off"]


def test_personne_perdue_10_s_coupe_le_suivi(suiveur):
    _en_suivi(suiveur)
    _attendre(suiveur, 9900)
    assert _etats(suiveur) == []                            # 9,9 s : il l'attend encore, à l'arrêt
    assert _roues(suiveur)[-1] == (0.0, 0.0)
    _attendre(suiveur, 100)
    assert _etats(suiveur) == ["off"]
    assert suiveur.journal.lignes[-1] == ("info", "suivi coupé : personne perdue depuis 10 s")
    suiveur.publies.clear()
    _tick(suiveur, 5)                                       # quelqu'un repasse : il ne repart pas
    assert _roues(suiveur) == []


def test_personne_jamais_vue_ou_douteuse_coupe_aussi(suiveur):
    suiveur.horloge["ms"] = 60000                           # le nœud tourne depuis une minute
    _recevoir(suiveur, "corps_sur/etat", ARME)
    _recevoir(suiveur, "route_state", "off")
    _recevoir(suiveur, "follow", '"on"')
    for _ in range(99):
        suiveur.horloge["ms"] += 100
        _placer(suiveur)
        suiveur.abonnements["vision/person_box"].rappel(    # confiance 0,3 : sous le seuil de 0,4
            types.SimpleNamespace(point=types.SimpleNamespace(x=0.0, y=0.35, z=0.3)))
        suiveur._on_tick()
    assert _etats(suiveur) == ["off", "on"]
    _attendre(suiveur, 100)
    assert _etats(suiveur) == ["off", "on", "off"]
    assert _roues(suiveur) == [(0.0, 0.0)]


def test_une_personne_revue_a_temps_remet_le_compte_a_zero(suiveur):
    _en_suivi(suiveur)
    _attendre(suiveur, 9000)
    _tick(suiveur)
    _attendre(suiveur, 9900)
    assert _etats(suiveur) == []


# Tout ce qui coupe, suivi lancé ou demande en attente.
ARRETS = [
    ("follow", '"off"'),
    ("follow", "off"),
    ("jeu/console", '{"cmd": "stop"}'),
    ("jeu/console", '{"cmd": "stop", "presence": true}'),
    ("rehearsal/chat_move", '{"cmd": "stop", "origine": "david"}'),
    ("rehearsal/chat_move", '{"cmd": "stop", "origine": "didier"}'),
    ("rehearsal/chat_move", '{"cmd": "stop", "origine": "autre"}'),
    ("rehearsal/chat_move", '"stop"'),
    ("rehearsal/chat_move", " STOP "),
    ("rehearsal/cmd", '"stop"'),
    ("rehearsal/cmd", "abort"),
    *[("corps_sur/etat", etat) for etat in PAS_ARME],
]
COUPURES = [("route_state", "on"), ("route_state", "goto"), *ARRETS]


@pytest.mark.parametrize("topic, texte", ARRETS)
def test_un_arret_pendant_l_attente_annule_la_demande(suiveur, topic, texte):
    _en_attente(suiveur)
    _recevoir(suiveur, topic, texte)
    assert _etats(suiveur) == ["off"]
    _recevoir(suiveur, "corps_sur/etat", ARME)
    _recevoir(suiveur, "route_state", "off")                # la coupure arrive juste après le STOP
    _tick(suiveur, 5)
    assert _roues(suiveur) == []
    assert _etats(suiveur) == ["off"]


@pytest.mark.parametrize("topic, texte", COUPURES)
def test_coupure_un_zero_franc_puis_silence_et_rien_ne_repart_seul(suiveur, topic, texte):
    _en_suivi(suiveur)
    _recevoir(suiveur, topic, texte)
    assert _etats(suiveur) == ["off"]
    _tick(suiveur, 5)                                       # la personne est toujours vue
    assert _roues(suiveur) == [(0.0, 0.0)]
    # Ni le retour de la route à « off », ni le corps sûr réarmé, ni un GO, ni une parole : seul un nouveau « Suis-moi ».
    _recevoir(suiveur, "route_state", "off")
    _recevoir(suiveur, "corps_sur/etat", ARME)
    _recevoir(suiveur, "rehearsal/cmd", '"start"')
    _recevoir(suiveur, "jeu/console", '{"cmd": "go", "presence": true}')
    _recevoir(suiveur, "rehearsal/chat_move", '{"cmd": "go", "origine": "david"}')
    _tick(suiveur, 5)
    assert _roues(suiveur) == [(0.0, 0.0)]
    assert _etats(suiveur) == ["off"]
    _recevoir(suiveur, "follow", '"on"')
    _tick(suiveur, 2)
    assert _roues(suiveur) == [(0.0, 0.0), (0.05, 0.0)]     # reparti de zéro, rampe comprise
    assert _etats(suiveur) == ["off", "on"]


@pytest.mark.parametrize("topic, texte", [
    ("route_state", "off"), ("route_state", "arrived"),
    ("jeu/console", '{"presence": true}'), ("jeu/console", '{"cmd": "go"}'), ("jeu/console", "pas du json"),
    ("rehearsal/chat_move", '{"cmd": "tourner", "angle_deg": 30}'), ("rehearsal/chat_move", "pas du json"),
    ("follow", '"peut-être"'),
    ("follow", '"on"'), ("rehearsal/cmd", '"start"'), ("corps_sur/etat", ARME),
    ("corps_sur/etat", '{"etat": "ARME", "zone": "ARRET"}'),  # obstacle : le corps sûr retient, il reste armé
])
def test_le_reste_ne_coupe_rien(suiveur, topic, texte):
    _en_suivi(suiveur)
    _recevoir(suiveur, topic, texte)
    _tick(suiveur)
    assert _roues(suiveur) == [(0.15, 0.0)]
    assert _etats(suiveur) == []


def test_un_stop_a_l_arret_ne_publie_rien(suiveur):
    for topic, texte in COUPURES:
        _recevoir(suiveur, topic, texte)
    _tick(suiveur, 2)
    assert _roues(suiveur) == []
    assert _etats(suiveur) == ["off"]


def test_n_ecrit_que_sa_demande_de_roues_son_etat_son_texte_et_la_designation(suiveur):
    assert sorted(suiveur.publishers) == ["cmd_vel_follow", "designate", "follow_info", "follow_state"]


def test_le_stop_de_la_console_est_celui_du_pont_et_de_la_telecommande():
    from theatre_contrats import console, topics
    assert json.dumps({"cmd": console.STOP}) == '{"cmd": "stop"}'
    assert (topics.JEU_CONSOLE, topics.REHEARSAL_CHAT_MOVE, topics.REHEARSAL_CMD, topics.CORPS_SUR_ETAT) == (
        "jeu/console", "rehearsal/chat_move", "rehearsal/cmd", "corps_sur/etat")


DEVANT = '{"azimut": -0.0}'      # `designate`, David pile dans l'axe


def _designations(noeud):
    return [p for t, p in noeud.publies if t == "designate"]


def test_le_suivi_verrouille_la_personne_d_en_face_et_la_rend_a_la_coupure(suiveur):
    """Sans verrou, la vision prend la plus grosse boîte : un passant peut devenir celui que Didier suit."""
    _recevoir(suiveur, "corps_sur/etat", ARME)
    _recevoir(suiveur, "route_state", "on")
    _recevoir(suiveur, "follow", '"on"')
    assert _designations(suiveur) == []                     # en attente : rien n'est verrouillé
    _recevoir(suiveur, "follow", '"off"')
    assert _designations(suiveur) == []                     # annulé en attente : rien à rendre
    _recevoir(suiveur, "follow", '"on"')
    _recevoir(suiveur, "route_state", "off")
    _tick(suiveur)
    assert _designations(suiveur) == [DEVANT]
    _recevoir(suiveur, "follow", '"on"')
    _tick(suiveur, 5)
    assert _designations(suiveur) == [DEVANT]                 # répété : jamais une autre personne en route
    _recevoir(suiveur, "jeu/console", '{"cmd": "stop"}')
    assert _designations(suiveur) == [DEVANT, "off"]
    _recevoir(suiveur, "follow", '"off"')
    assert _designations(suiveur) == [DEVANT, "off"]          # déjà coupé : « c'est moi » du gant reste en place


@pytest.mark.parametrize("degres, azimut", [(5.0, -0.1516), (-5.0, 0.1516)])
def test_david_est_designe_la_ou_il_est_a_gauche_negatif(suiveur, degres, azimut):
    """T241 : pas « la personne la plus centrée », qui peut être un passant."""
    _demander(suiveur)
    _tick(suiveur, 1, degres)
    (message,) = _designations(suiveur)
    assert json.loads(message) == {"azimut": pytest.approx(azimut, abs=0.0001)}


# ---------------------------------------------------------------- suivre David, pas un passant (§3 bis)
def _infos(noeud):
    return [p for t, p in noeud.publies if t == "follow_info"]


def _boite(noeud, azimut, hauteur=0.35):
    noeud.abonnements["vision/person_box"].rappel(
        types.SimpleNamespace(point=types.SimpleNamespace(x=azimut, y=hauteur, z=0.9)))


def _demander(noeud):
    _recevoir(noeud, "corps_sur/etat", ARME)
    _recevoir(noeud, "route_state", "off")
    _recevoir(noeud, "follow", '"on"')


def _en_rotation(noeud, degres=164.0):
    """Suivi demandé, David derrière lui, un passant en face (à qui il ne doit rien)."""
    _demander(noeud)
    _tick(noeud, 2, degres)
    assert _roues(noeud) == [(0.0, 0.15), (0.0, 0.3)]      # témoin : il tourne à gauche, sans avancer
    assert _designations(noeud) == []
    noeud.publies.clear()


def test_david_derriere_il_se_tourne_sans_avancer_puis_le_designe_et_le_suit(suiveur):
    _demander(suiveur)
    _tick(suiveur, 5, 164.0)
    assert _roues(suiveur) == [(0.0, 0.15), (0.0, 0.3), (0.0, 0.45), (0.0, 0.6), (0.0, 0.6)]
    assert _designations(suiveur) == []
    _tick(suiveur, 3, 0.0)
    assert _roues(suiveur)[5:] == [(0.0, 0.0), (0.05, 0.0), (0.1, 0.0)]   # zéro franc, puis la caméra conduit
    assert _designations(suiveur) == [DEVANT]


def test_david_a_droite_il_tourne_a_droite(suiveur):
    _demander(suiveur)
    _tick(suiveur, 2, -90.0)
    assert _roues(suiveur) == [(0.0, -0.15), (0.0, -0.3)]


def test_david_sort_de_l_axe_pendant_le_suivi_l_avance_tombe_a_zero(suiveur):
    _en_suivi(suiveur)
    _tick(suiveur, 2, 30.0)
    _tick(suiveur, 2, 0.0)
    assert _roues(suiveur) == [(0.0, 0.15), (0.0, 0.3), (0.0, 0.0), (0.05, 0.0)]


@pytest.mark.parametrize("topic, texte", COUPURES)
def test_tout_ce_qui_coupe_coupe_aussi_la_rotation(suiveur, topic, texte):
    """Tout STOP, une route on/goto, un corps sûr pas armé : un zéro franc, puis plus rien."""
    _en_rotation(suiveur)
    _recevoir(suiveur, topic, texte)
    assert _etats(suiveur) == ["off"]
    _recevoir(suiveur, "route_state", "off")
    _recevoir(suiveur, "corps_sur/etat", ARME)
    _tick(suiveur, 5, 164.0)                                # David est toujours derrière lui
    assert _roues(suiveur) == [(0.0, 0.0)]
    assert _etats(suiveur) == ["off"]
    assert _designations(suiveur) == []                     # rien désigné : rien à rendre
    # Relancé, il tourne de nouveau, et finit encore par un zéro franc.
    suiveur.publies.clear()
    _recevoir(suiveur, "follow", '"on"')
    _tick(suiveur, 1, 164.0)
    _tick(suiveur, 1, 0.0)
    assert _roues(suiveur) == [(0.0, 0.15), (0.0, 0.0)]


def test_30_s_de_rotation_sans_une_boite_de_david_coupent(suiveur):
    """§3 bis, règle 9 c : 30,0 s après le départ, au 300e tick."""
    _demander(suiveur)
    _tick(suiveur, 299, 164.0)
    assert _etats(suiveur) == ["off", "on"]
    assert _roues(suiveur)[-1] == (0.0, 0.6)
    _tick(suiveur, 3, 164.0)
    assert _etats(suiveur) == ["off", "on", "off"]
    assert _roues(suiveur)[299:] == [(0.0, 0.0)]            # au tick même de la coupure, puis silence
    assert _infos(suiveur)[-1] == "suivi coupé : il n'arrive pas à se tourner vers toi"
    suiveur.publies.clear()
    _recevoir(suiveur, "follow", '"on"')
    _tick(suiveur, 2, 164.0)
    assert _roues(suiveur) == [(0.0, 0.15), (0.0, 0.3)]     # relancé : le compte repart de zéro


def test_les_10_s_sans_le_voir_repartent_de_zero_a_la_fin_de_la_rotation(suiveur):
    """15 s de rotation ne coupent rien ; puis David dans l'axe, jamais vu : coupé 10,0 s après, pas avant."""
    _demander(suiveur)
    _tick(suiveur, 150, 164.0)
    _attendre(suiveur, 100)                                 # la rotation finit ici
    _attendre(suiveur, 9900)
    assert _etats(suiveur) == ["off", "on"]
    _attendre(suiveur, 100)
    assert _etats(suiveur) == ["off", "on", "off"]
    assert _infos(suiveur)[-1] == "suivi coupé : personne perdue depuis 10 s"


def _jusqu_a_la_coupure(noeud, cycle, boite):
    """Répète `cycle` (un écart de cap par tick de 0,1 s, None = David muet et sa position périmée) -> durée en ms."""
    _demander(noeud)
    while noeud.follow.enabled:
        assert noeud.horloge["ms"] < 2_100_000, "toujours en route au bout de 35 min"
        degres = cycle[noeud.horloge["ms"] // 100 % len(cycle)]
        noeud.horloge["ms"] += 100
        if degres is None:
            noeud.guide._david = None
        else:
            _placer(noeud, degres)
        boite(noeud)
        noeud._on_tick()
    return noeud.horloge["ms"]


def _douteuse(noeud):
    """À la place exacte de David, mais sous le seuil de confiance (0,3 pour 0,4)."""
    noeud.abonnements["vision/person_box"].rappel(
        types.SimpleNamespace(point=types.SimpleNamespace(x=0.0, y=0.35, z=0.3)))


TOURNE_PAS = "suivi coupé : il n'arrive pas à se tourner vers toi"
PERDUE = "suivi coupé : personne perdue depuis 30 s"
INCONNUE = "suivi coupé : position de David ou cap de Didier inconnu"


@pytest.mark.parametrize("boite", [lambda n: _boite(n, 0.6), lambda n: _boite(n, 0.0, 0.72), lambda n: None, _douteuse],
                         ids=["passant", "passant-devant-lui", "personne", "douteuse"])
@pytest.mark.parametrize("cycle, cause", [
    ([90.0] * 20 + [0.0] * 20, TOURNE_PAS),                 # rotation 2 s, désignation, 2 s sans lui, rotation…
    ([90.0] * 20 + [0.0] * 5, PERDUE),                      # il repart avant même la seconde du remède
    ([90.0] * 20 + [None] * 19 + [0.0], TOURNE_PAS),        # sa position se perd entre deux rotations
    ([90.0] * 10 + [None] * 10, INCONNUE),                  # …et manque au moment de la coupure
    ([15.0, 5.0], TOURNE_PAS),                              # il oscille autour de 10°, jamais tenu
    ([15.0] + [0.0] * 99, PERDUE),                          # 0,1 s de rotation toutes les 10 s : durait 33 min
], ids=["designe", "bref", "position-perdue", "position-absente", "oscille", "pire"])
def test_aucun_enchainement_ne_dure_plus_de_30_s_sans_une_boite_de_david(suiveur, cycle, cause, boite):
    """§3 bis, règle 9 c : rotation, désignation, mauvaise boîte, rotation… Chaque rotation remet les 10 s à zéro ;
    les 30 s, elles, ne repartent que sur une boîte de David. Le texte dit s'il tournait au dernier tick."""
    assert _jusqu_a_la_coupure(suiveur, cycle, boite) == 30_000
    assert _etats(suiveur) == ["off", "on", "off"]
    assert _infos(suiveur)[-1] == cause
    assert _roues(suiveur)[-1] == (0.0, 0.0)
    assert all(lin == 0.0 for lin, _ in _roues(suiveur))    # et il n'a jamais avancé
    assert _designations(suiveur)[-1:] in ([], ["off"])     # la vision est rendue, si elle avait été prise
    fait = len(_roues(suiveur))
    _tick(suiveur, 5)
    assert len(_roues(suiveur)) == fait                     # coupé : David revu, il ne repart pas


def test_une_boite_de_david_fait_repartir_les_30_s(suiveur):
    """Trois fois 25 s de rotation, David vu entre deux : le suivi tient."""
    _demander(suiveur)
    for _ in range(3):
        _tick(suiveur, 250, 164.0)
        _tick(suiveur, 3, 0.0)
        assert _roues(suiveur)[-2:] == [(0.05, 0.0), (0.1, 0.0)]
    assert _etats(suiveur) == ["off", "on"]


@pytest.mark.parametrize("champ", [0, 1, 2])
def test_une_boite_non_finie_ne_fait_ni_avancer_ni_durer_le_suivi(suiveur, champ):
    boite = [0.0, 0.35, 0.9]
    boite[champ] = math.nan
    _demander(suiveur)
    for _ in range(100):
        suiveur.horloge["ms"] += 100
        _placer(suiveur)
        suiveur.abonnements["vision/person_box"].rappel(types.SimpleNamespace(
            point=types.SimpleNamespace(x=boite[0], y=boite[1], z=boite[2])))
        suiveur._on_tick()
    assert _roues(suiveur) == [(0.0, 0.0)]                  # le zéro de la coupure, à 10 s
    assert _etats(suiveur) == ["off", "on", "off"]


# ---------------------------------------------------------------- la caméra de Didier, pas une autre (règle 9 d)
AUTRES_CAMERAS = ["webcam", '"webcam"', "", "inconnue"]
REFUS_CAMERA = "refusé : la vision n'est pas sur la caméra de Didier (Gazebo)"


@pytest.mark.parametrize("source", [None, *AUTRES_CAMERAS])
def test_autre_camera_ou_jamais_annoncee_refuse_et_y_revenir_ne_relance_rien(suiveur, source):
    if source is None:
        suiveur.camera_ok = False                           # l'état du constructeur, gravé plus bas
    else:
        _recevoir(suiveur, "camera_source_state", source)
    _demander(suiveur)
    assert _infos(suiveur) == ["", REFUS_CAMERA]
    _recevoir(suiveur, "camera_source_state", "gazebo")
    _tick(suiveur, 3)
    assert _roues(suiveur) == []
    assert _etats(suiveur) == ["off"]
    _recevoir(suiveur, "follow", '"on"')
    _tick(suiveur, 2)
    assert _roues(suiveur) == [(0.05, 0.0)]


def test_camera_inconnue_au_demarrage_du_noeud(suiveur):
    assert type(suiveur)().camera_ok is False


@pytest.mark.parametrize("source", AUTRES_CAMERAS)
@pytest.mark.parametrize("degres, vitesse", [(0.0, (0.15, 0.0)), (164.0, (0.0, 0.15))], ids=["suit", "tourne"])
def test_changer_de_camera_en_route_coupe(suiveur, degres, vitesse, source):
    _en_suivi(suiveur)
    _tick(suiveur, 1, degres)
    assert _roues(suiveur) == [vitesse]
    _recevoir(suiveur, "camera_source_state", source)
    assert _infos(suiveur)[-1] == "suivi coupé : la vision n'est pas sur la caméra de Didier (Gazebo)"
    _recevoir(suiveur, "camera_source_state", "gazebo")
    _tick(suiveur, 5, degres)
    assert _roues(suiveur) == [vitesse, (0.0, 0.0)]         # un zéro franc, puis rien
    assert _etats(suiveur) == ["off"]


def test_changer_de_camera_pendant_l_attente_annule_la_demande(suiveur):
    _en_attente(suiveur)
    _recevoir(suiveur, "camera_source_state", "webcam")
    _recevoir(suiveur, "camera_source_state", "gazebo")
    _recevoir(suiveur, "route_state", "off")
    _tick(suiveur, 3)
    assert _roues(suiveur) == []
    assert _etats(suiveur) == ["off"]


def test_la_camera_de_didier_a_le_nom_que_lui_donne_la_vision():
    """Le cœur n'importe pas didier_vision : ses constantes sont lues dans l'arbre du module."""
    vision = Path(__file__).resolve().parents[3] / "didier_vision" / "didier_vision"

    def constante(fichier, nom):
        return [ast.literal_eval(n.value) for n in ast.parse((vision / fichier).read_text(encoding="utf-8")).body
                if isinstance(n, ast.Assign) and n.targets[0].id == nom]
    assert constante("tracking/camera_source.py", "SOURCE_GAZEBO") == ["gazebo"]
    assert constante("nodes/person_tracker_node.py", "CAMERA_SOURCE_STATE_TOPIC") == ["camera_source_state"]


def test_un_passant_ne_fait_ni_avancer_ni_tourner_ni_durer_le_suivi(suiveur):
    """Le couple de la séance : boîte sûre et proche, mais pas là où est David."""
    _demander(suiveur)
    for _ in range(100):
        suiveur.horloge["ms"] += 100
        _placer(suiveur)
        _boite(suiveur, 0.6)
        suiveur._on_tick()
    assert _roues(suiveur) == [(0.0, 0.0)]                  # le zéro de la coupure
    assert _etats(suiveur) == ["off", "on", "off"]
    # Désigné, puis redésigné chaque fois que le passant est tenu 1 s, rendu à la coupure.
    assert _designations(suiveur) == [DEVANT] + ["off", DEVANT] * 9 + ["off"]
    assert _infos(suiveur) == ["", "il ne te voit pas", "suivi coupé : personne perdue depuis 10 s"]


@pytest.mark.parametrize("muet", ["scene/partenaire", "ground_truth/odom"])
def test_position_perimee_il_s_arrete_ignore_tout_le_monde_puis_se_coupe(suiveur, muet):
    _en_suivi(suiveur)
    suiveur.abonnements[muet].rappel = lambda msg: None     # la source se tait
    _tick(suiveur, 20)
    assert _roues(suiveur)[-1] == (0.25, 0.0)               # 2,0 s : encore bonne
    suiveur.publies.clear()
    _tick(suiveur, 99)                                      # 2,1 s et au-delà, quelqu'un en face
    assert _roues(suiveur) == [(0.0, 0.0)]
    assert _etats(suiveur) == []
    _tick(suiveur)
    assert _etats(suiveur) == ["off"]
    assert _infos(suiveur) == ["il attend : ta position ou la sienne manque", "suivi coupé : position de David ou cap de Didier inconnu"]


def test_position_perimee_pendant_la_rotation_zero_franc_et_la_reprise_finit_par_un_zero(suiveur):
    _en_rotation(suiveur)
    suiveur.horloge["ms"] += 501                            # cap plus vieux que 0,5 s : il ne tourne plus à l'aveugle
    suiveur._on_tick()
    suiveur._on_tick()
    assert _roues(suiveur) == [(0.0, 0.0)]
    _tick(suiveur, 1, 164.0)
    _tick(suiveur, 1, 0.0)
    assert _roues(suiveur) == [(0.0, 0.0), (0.0, 0.15), (0.0, 0.0)]


@pytest.mark.parametrize("texte", ["pas du json", '{"x": 1, "y": 2}', '{"x": NaN, "y": 0, "repere": "monde"}'])
def test_une_position_illisible_est_refusee_et_ne_rajeunit_rien(suiveur, texte):
    _placer(suiveur)                                        # à 0 ms
    suiveur.horloge["ms"] = 1500
    _recevoir(suiveur, "scene/partenaire", texte)
    assert suiveur.journal.lignes[-1][0] == "warning"
    assert suiveur.guide.ecart(2000) == 0.0                 # celle de 0 ms tient encore
    suiveur.horloge["ms"] = 2001
    suiveur.abonnements["ground_truth/odom"].rappel(types.SimpleNamespace(pose=types.SimpleNamespace(
        pose=types.SimpleNamespace(position=types.SimpleNamespace(x=0.0, y=0.0),
                                   orientation=types.SimpleNamespace(z=0.0, w=1.0)))))
    assert suiveur.guide.ecart(2001) is None


def test_follow_info_latche_dit_ce_qui_se_passe(suiveur):
    qos = suiveur.publishers["follow_info"].qos
    assert (qos.depth, qos.durability) == (1, "TRANSIENT_LOCAL")
    _demander(suiveur)
    _tick(suiveur, 2, 90.0)
    _tick(suiveur, 3, 0.0)
    for _ in range(10):                                     # hauteur 0,55, la cible par défaut
        suiveur.horloge["ms"] += 100
        _placer(suiveur, distance=4.0)
        _boite(suiveur, 0.0, 0.55)
        suiveur._on_tick()
    _recevoir(suiveur, "jeu/console", '{"cmd": "stop"}')
    _recevoir(suiveur, "corps_sur/etat", VERROU)
    _recevoir(suiveur, "follow", '"on"')
    _recevoir(suiveur, "corps_sur/etat", ARME)
    _recevoir(suiveur, "route_state", "on")
    _recevoir(suiveur, "follow", '"on"')
    assert _infos(suiveur) == [
        "", "il se tourne vers toi", "il ne te voit pas", "il te suit", "il est assez près",
        "suivi coupé : STOP de la console", "refusé : le corps sûr n'est pas armé", ""]


# ---------------------------------------------------------------- qui conduit, qui surveille, qui est figé
def _conduire(noeud, topic, lin=0.0, ang=0.0):
    twist = rclpy_factice.Twist()
    twist.linear.x, twist.angular.z = lin, ang
    noeud.abonnements[topic].rappel(twist)


@pytest.mark.parametrize("topic, lin, ang", [
    ("cmd_vel_remote", 0.0, 0.0),                           # manche armé, au centre : elle tient déjà les roues
    ("cmd_vel_remote", 0.2, 0.0), ("cmd_vel_web", 0.1, 0.0), ("cmd_vel_web", 0.0, -0.2)])
def test_david_reprend_la_conduite_le_suivi_ne_revient_pas_seul(suiveur, topic, lin, ang):
    """T240 : masqué par le mux, il repartait 0,5 s après le relâchement."""
    _en_suivi(suiveur)
    _conduire(suiveur, topic, lin, ang)
    _tick(suiveur, 5)
    assert _roues(suiveur) == [(0.0, 0.0)]
    assert _infos(suiveur)[-1] == "suivi coupé : tu as repris la conduite"
    _conduire(suiveur, topic, lin, ang)
    suiveur.horloge["ms"] += 500
    _recevoir(suiveur, "follow", '"on"')                    # il conduit encore
    assert _etats(suiveur) == ["off"]
    assert _infos(suiveur)[-1] == "refusé : tu conduis à la main"
    suiveur.horloge["ms"] += 1
    _recevoir(suiveur, "follow", '"on"')
    assert _etats(suiveur) == ["off", "on"]


def test_le_zero_du_pont_web_n_est_pas_une_conduite(suiveur):
    _en_suivi(suiveur)
    _conduire(suiveur, "cmd_vel_web")
    _tick(suiveur)
    assert _etats(suiveur) == []


PRESENCE = ("jeu/console", '{"presence": true}')


def test_page_perdue_3_s_coupe_le_suivi(suiveur):
    """T235 : pont web mort, il ne peut plus envoyer `follow off`."""
    _en_suivi(suiveur)
    _recevoir(suiveur, *PRESENCE)
    _tick(suiveur, 30)
    assert _etats(suiveur) == []                            # 3,0 s
    _tick(suiveur)
    assert _etats(suiveur) == ["off"]
    assert _infos(suiveur)[-1] == "suivi coupé : plus aucune page ne le surveille"
    _recevoir(suiveur, *PRESENCE)                           # elle revient : rien ne repart
    _tick(suiveur, 3)
    assert _etats(suiveur) == ["off"]


def test_page_fermee_avant_le_depart_ne_surveille_pas_ce_suivi(suiveur):
    _recevoir(suiveur, *PRESENCE)
    suiveur.horloge["ms"] += 3001
    _en_suivi(suiveur)
    _tick(suiveur, 40)
    assert _etats(suiveur) == []


def test_page_ouverte_avant_le_depart_le_surveille(suiveur):
    _recevoir(suiveur, *PRESENCE)
    _en_suivi(suiveur)                                      # 0,3 s
    _tick(suiveur, 27)
    assert _etats(suiveur) == []
    _tick(suiveur)
    assert _etats(suiveur) == ["off"]


@pytest.mark.parametrize("ms, etats", [(2000, []), (2001, ["off"])])
def test_fige_plus_de_2_s_il_se_coupe_au_degel(suiveur, ms, etats):
    """T236 : pendant le gel, un STOP a pu être évincé de sa file."""
    _en_suivi(suiveur)
    suiveur.horloge["ms"] += ms
    _placer(suiveur)
    _personne_loin(suiveur)
    suiveur._on_tick()
    assert _etats(suiveur) == etats


@pytest.mark.parametrize("il_y_a_s, etats", [(1.9, ["off", "on"]), (2.1, ["off"])])
def test_un_follow_on_reste_en_file_pendant_un_gel_est_refuse(suiveur, il_y_a_s, etats):
    """Relecture du 31/12 : il partait au dégel, même après un STOP évincé de sa file. « off », lui, passe toujours."""
    _recevoir(suiveur, "corps_sur/etat", ARME)
    _recevoir(suiveur, "route_state", "off")
    _recevoir(suiveur, "follow", '"on"', il_y_a_s)
    assert _etats(suiveur) == etats
    _recevoir(suiveur, "follow", '"off"', 60)
    assert _etats(suiveur)[-1] == "off"


def test_heure_d_arrivee_inconnue_pas_de_depart(suiveur):
    _recevoir(suiveur, "corps_sur/etat", ARME)
    _recevoir(suiveur, "route_state", "off")
    suiveur.abonnements["follow"].rappel(rclpy_factice.StringTime(msg='"on"'), {})
    assert _etats(suiveur) == ["off"]
    assert _infos(suiveur)[-1] == "refusé : demande trop vieille, redemande"


@pytest.mark.parametrize("par_la_route", [True, False])
def test_fige_pendant_l_attente_la_demande_tombe(suiveur, par_la_route):
    _en_attente(suiveur)
    suiveur.horloge["ms"] += 2001
    if par_la_route:
        _recevoir(suiveur, "route_state", "off")
    _tick(suiveur)
    _recevoir(suiveur, "route_state", "off")
    assert _etats(suiveur) == ["off"]


def test_page_perdue_pendant_l_attente_annule_la_demande(suiveur):
    """Relecture du 31/12 : le suivi partait, et plus rien ne le surveillait."""
    _recevoir(suiveur, *PRESENCE)
    _en_attente(suiveur)
    _tick(suiveur, 30)
    assert _etats(suiveur) == []                            # 3,0 s
    _tick(suiveur)
    _recevoir(suiveur, "route_state", "off")
    _tick(suiveur, 5)
    assert _etats(suiveur) == ["off"]
    assert _roues(suiveur) == []


def test_un_noeud_ancien_n_est_pas_dit_fige_a_son_premier_suivi(suiveur):
    suiveur.horloge["ms"] = 60000
    _en_suivi(suiveur)


@pytest.mark.parametrize("ordre", ["off", "on", '{"azimut": 0.2}'])
def test_une_designation_venue_d_ailleurs_coupe_le_suivi(suiveur, ordre):
    """T237 : « regard libre » ou « c'est moi » relâchait la personne, le suivi continuait."""
    _en_suivi(suiveur)
    _recevoir(suiveur, "designate", DEVANT)                 # l'écho de la sienne
    _tick(suiveur)
    assert _etats(suiveur) == []
    suiveur.publies.clear()
    _recevoir(suiveur, "designate", ordre)
    assert _etats(suiveur) == ["off"]
    assert _designations(suiveur) == []                     # « c'est moi » : son choix reste à la vision


@pytest.mark.parametrize("ms, etats", [(1700, []), (1701, ["off"])])
def test_un_echo_perdu_ne_masque_pas_longtemps_la_designation_d_un_autre(suiveur, ms, etats):
    """Sa désignation, partie à 0,1 s ; `_en_suivi` finit à 0,3 s. Au-delà de 2 s, elle ne compte plus."""
    _en_suivi(suiveur)
    suiveur.horloge["ms"] += ms + 100
    _recevoir(suiveur, "designate", DEVANT)
    assert _etats(suiveur) == etats


def test_l_echo_de_sa_coupure_ne_coupe_pas_le_suivi_d_apres(suiveur):
    _en_suivi(suiveur)
    _recevoir(suiveur, "follow", '"off"')                   # publie `designate` off
    _recevoir(suiveur, "follow", '"on"')
    _recevoir(suiveur, "designate", DEVANT)
    _recevoir(suiveur, "designate", "off")
    assert _etats(suiveur) == ["off", "on"]


def test_l_etat_est_republie_chaque_seconde(suiveur):
    from theatre_contrats import suivi
    assert suivi.PEREMPTION_S == 3.0
    _en_suivi(suiveur)
    next(m for m in suiveur.minuteurs if m.periode == 1.0).rappel()
    assert _etats(suiveur) == ["on"]
