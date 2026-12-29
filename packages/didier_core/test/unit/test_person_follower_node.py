"""Nœud `person_follower` (spec-suiveur-sim.md §3) avec rclpy SIMULÉ : qui a le droit de le lancer,
tout ce qui le coupe, l'état qu'il publie. La conduite elle-même est gravée par test_follow_control.py.

Le suiveur et route_driver publient sur le MÊME topic roues (cmd_vel_follow) : ces tests gravent
qu'ils n'y sont jamais ensemble, et qu'un STOP ne se défait que par un nouveau `follow on`.
Contrôlé par mutation (une par règle du §3, rapportées dans la PR).
"""
import json
import types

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
    return noeud


def _recevoir(noeud, topic, texte):
    noeud.abonnements[topic].rappel(rclpy_factice.StringTime(msg=texte))


def _personne_loin(noeud):
    """Personne au centre, loin (hauteur 0,35, cible 0,55), sûre : tout droit, 0,25 m/s au plus."""
    noeud.abonnements["vision/person_box"].rappel(
        types.SimpleNamespace(point=types.SimpleNamespace(x=0.0, y=0.35, z=0.9)))


def _tick(noeud, n=1):
    for _ in range(n):
        noeud.horloge["ms"] += 100
        _personne_loin(noeud)
        noeud._on_tick()


def _roues(noeud):
    return [p for t, p in noeud.publies if t == "cmd_vel_follow"]


def _etats(noeud):
    return [p for t, p in noeud.publies if t == "follow_state"]


ARME = '{"etat": "ARME", "cause": "", "zone": "LIBRE"}'


def _attendre(noeud, ms):
    """Le temps passe, personne en vue."""
    for _ in range(ms // 100):
        noeud.horloge["ms"] += 100
        noeud._on_tick()


def _en_suivi(noeud, route="off"):
    _recevoir(noeud, "corps_sur/etat", ARME)
    _recevoir(noeud, "route_state", route)
    _recevoir(noeud, "follow", '"on"')
    _tick(noeud, 2)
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
    for topic in ("route_state", "corps_sur/etat"):         # sinon l'état d'avant son démarrage est perdu
        qos = suiveur.abonnements[topic].qos
        assert (qos.depth, qos.durability) == (1, "TRANSIENT_LOCAL")


@pytest.mark.parametrize("topic", ["follow", "jeu/console", "rehearsal/chat_move", "rehearsal/cmd", "vision/person_box"])
def test_les_ordres_sont_volatils(suiveur, topic):
    """Publieurs volatils : un abonné latché ne recevrait AUCUN de leurs messages, STOP compris. L'entier
    10 est le profil volatile de rclpy, profondeur 10."""
    assert suiveur.abonnements[topic].qos == 10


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
    _tick(suiveur, 2)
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
    _tick(suiveur)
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


def test_n_ecrit_que_sa_demande_de_roues_son_etat_et_la_designation(suiveur):
    assert sorted(suiveur.publishers) == ["cmd_vel_follow", "designate", "follow_state"]


def test_le_stop_de_la_console_est_celui_du_pont_et_de_la_telecommande():
    from theatre_contrats import console, topics
    assert json.dumps({"cmd": console.STOP}) == '{"cmd": "stop"}'
    assert (topics.JEU_CONSOLE, topics.REHEARSAL_CHAT_MOVE, topics.REHEARSAL_CMD, topics.CORPS_SUR_ETAT) == (
        "jeu/console", "rehearsal/chat_move", "rehearsal/cmd", "corps_sur/etat")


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
    assert _designations(suiveur) == ["on"]
    _recevoir(suiveur, "follow", '"on"')
    assert _designations(suiveur) == ["on"]                 # répété : jamais une autre personne en route
    _recevoir(suiveur, "jeu/console", '{"cmd": "stop"}')
    assert _designations(suiveur) == ["on", "off"]
    _recevoir(suiveur, "follow", '"off"')
    assert _designations(suiveur) == ["on", "off"]          # déjà coupé : « c'est moi » du gant reste en place
