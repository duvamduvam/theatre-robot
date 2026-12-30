"""Contrats GELÉS de la salle de répétition (didier_rehearsal) — lus dans les
VRAIS fichiers (package, itinéraire, launch de bringup), jamais des copies.

Trois garanties :
 1. plafonds durs IDENTIQUES à ceux du suivi de personne (même créneau du
    mux, mêmes 50 kg) ;
 2. ANTI-FUITE : le package sim-only n'est référencé nulle part dans le code
    embarqué (robot/, didier_bringup, didier_drive, didier_web) ;
 3. l'itinéraire livré (config/rue.yaml) est valide, reste sur le trottoir du
    monde rue.sdf, et ses POI sont exactement ceux attendus ;
 4. lot R3 « chantiers » : itinéraire (30 POI dans l'ordre de la marche, étude
    §13.3) et scénario (20 bugs du §13.5 ; ses 30 lubies supprimées en L5-3b) gravés, topics et bornes
    partagés avec chat_node gravés.
"""
import pathlib

import pytest
import yaml

from didier_core.move.follow_control import ABS_MAX_ANG as FOLLOW_MAX_ANG, ABS_MAX_LIN as FOLLOW_MAX_LIN
from didier_rehearsal import contracts
from didier_rehearsal.route import load_route
from theatre_contrats import chat_move, topics

ROOT = pathlib.Path(__file__).resolve().parents[4] / "legacy" / "dadou_robot_ros"
PACKAGES = ROOT.parents[1] / "packages"          # packages/ du mono-dépôt (L1e-1)
PKG = PACKAGES / "didier_rehearsal"

# Géométrie du trottoir de rue.sdf (dupliquée depuis la spec du monde, étude
# §12 : trottoir 70 x 3 centré (30, 0) -> x ∈ [-5, 65], y ∈ [-1.5, 1.5]).
TROTTOIR_X = (-5.0, 65.0)
TROTTOIR_Y = (-1.5, 1.5)


def test_plafonds_identiques_au_suivi():
    assert contracts.ABS_MAX_LIN == FOLLOW_MAX_LIN == 0.5
    assert contracts.ABS_MAX_ANG == FOLLOW_MAX_ANG == 1.0


def test_sortie_sur_le_creneau_du_suivi_jamais_cmd_vel_final():
    assert contracts.CMD_VEL_TOPIC == "cmd_vel_follow"
    assert contracts.CMD_VEL_TOPIC != "cmd_vel"
    # RELATIF depuis L1b (namespace par robot) ; le topic gz reste absolu, cf. ci-dessous.
    assert contracts.ODOM_TOPIC == "ground_truth/odom"
    assert contracts.ROUTE_CMD_TOPIC == topics.ROUTE == "route"      # « suis-moi » dit ou tapé la coupe
    assert contracts.ROUTE_STATE_TOPIC == topics.ROUTE_STATE == "route_state"
    assert contracts.ROUTE_STATES == ("on", "off", "goto", "arrived")   # person_follower ne suit que sur off/arrived
    # Revue I1 (22/10) : cause latchée de l'état, "boot" | "cmd".
    assert contracts.ROUTE_STATE_CAUSE_TOPIC == "route_state_cause"
    assert contracts.ROUTE_SPEED_STATE_TOPIC == "route_speed_state"
    assert contracts.ROUTE_STATE_CAUSES == ("boot", "cmd", "muet")


def test_verite_terrain_declaree_dans_le_xacro_et_le_bridge():
    """Le topic de pose consommé par le cheminement doit exister de bout en
    bout : plugin OdometryPublisher dans le xacro gz ET entrée GZ_TO_ROS du
    bridge, avec le MÊME nom que le contrat côté ROS (relatif depuis L1b) et le
    nom gz du plugin (absolu, le monde gz ignore les namespaces ROS). Lu dans
    les vrais fichiers."""
    xacro = (PACKAGES / "didier_description" / "urdf"
             / "dadou_robot_gz.urdf.xacro").read_text(encoding="utf-8")
    assert "gz::sim::systems::OdometryPublisher" in xacro
    assert "<odom_topic>/ground_truth/odom</odom_topic>" in xacro
    bridge = yaml.safe_load((PACKAGES / "didier_sim" / "config"
                             / "gz_bridge.yaml").read_text(encoding="utf-8"))
    entries = [e for e in bridge if e["ros_topic_name"] == contracts.ODOM_TOPIC]
    assert len(entries) == 1
    assert entries[0]["ros_type_name"] == "nav_msgs/msg/Odometry"
    assert entries[0]["direction"] == "GZ_TO_ROS"
    assert entries[0]["gz_topic_name"] == "/ground_truth/odom"


def test_anti_fuite_aucune_reference_dans_le_code_embarque():
    zones = [
        PACKAGES / "didier_core" / "didier_core",   # ex-robot/ (L1e-3c)
        ROOT.parents[1] / "machines" / "robot" / "ros2",   # ex conf/ros2 du robot (L1e-4c)
        PACKAGES / "didier_bringup",
        PACKAGES / "didier_drive",
        PACKAGES / "didier_web",
    ]
    fuites = []
    for zone in zones:
        for path in zone.rglob("*"):
            if not path.is_file() or path.suffix not in (".py", ".xml", ".yaml", ".yml", ".sh", ".txt", ".cfg"):
                continue
            if "tests" in path.parts or "test" in path.parts:   # les tests ont le droit d'en parler (test/ des paquets depuis L5-1/L5-4)
                continue
            if "didier_rehearsal" in path.read_text(encoding="utf-8", errors="ignore"):
                fuites.append(str(path.relative_to(ROOT)))
    assert fuites == [], f"didier_rehearsal référencé dans le code embarqué : {fuites}"


def test_itineraire_rue_valide_et_sur_le_trottoir():
    with (PKG / "config" / "rue.yaml").open(encoding="utf-8") as f:
        route = load_route(yaml.safe_load(f))
    assert route.name == "hangar-a-bananes"
    assert len(route.waypoints) == 10
    for x, y in route.waypoints:
        assert TROTTOIR_X[0] <= x <= TROTTOIR_X[1]
        assert TROTTOIR_Y[0] <= y <= TROTTOIR_Y[1]
    # Monotone en x : on va vers le hangar, jamais en arrière.
    xs = [x for x, _ in route.waypoints]
    assert xs == sorted(xs)
    assert tuple(p.name for p in route.pois) == (
        "lampadaire_1", "banc", "boulangerie", "lampadaire_2", "chien",
        "poubelle", "terrasse", "lampadaire_3", "hangar_bananes",
    )


def test_relais_jamais_sur_la_chaine_de_securite():
    """Aucun point de relais ne touche /cmd_vel final, la télécommande ni le
    web : un relais ne peut être posé que sur ce que rehearsal.launch.py lance."""
    for name, (amont, aval, typ) in contracts.RELAYS.items():
        assert aval == name
        assert amont == f"{name}_raw"
        assert aval not in ("cmd_vel", "cmd_vel_mux", "cmd_vel_remote", "cmd_vel_web", "e_stop", "wheels")
        assert typ in ("twist", "string_time")
    assert set(contracts.RELAY_OPS) == {"pass", "drop", "delay", "freeze", "zero"}
    assert contracts.HEARTBEAT_TIMEOUT_MS == 1000
    assert contracts.FAULT_MAX_DURATION_S["kill"] == 0.0 and contracts.FAULT_MAX_DURATION_S["pause"] == 30.0


def test_scenarios_livres_valides():
    """Chaque YAML de config/scenarios/ se charge (refus explicite sinon) et ne
    cible que des processus/relais des listes blanches — par construction."""
    from didier_rehearsal.scenario import load_scenario
    files = sorted((PKG / "config" / "scenarios").glob("*.yaml"))
    assert [f.name for f in files] == ["chantiers-conversation.yaml", "chantiers.yaml", "demo.yaml", "jeu-a1.yaml"]
    for f in files:
        sc = load_scenario(yaml.safe_load(f.read_text(encoding="utf-8")))
        # jeu-a1 (lot A1) est VIDE exprès : le sélecteur de jeu décide seul,
        # un tirage du régisseur ferait doublon avec ses lubies.
        if f.name == "jeu-a1.yaml":
            assert sc.faults == () and sc.duration_s == 3600.0, f.name
        else:
            assert sc.faults, f.name
    demo = load_scenario(yaml.safe_load((PKG / "config" / "scenarios" / "demo.yaml").read_text(encoding="utf-8")))
    # couverture : chaque type de panne au moins une fois dans la démo (V-R2 s'en sert)
    assert {f.type for f in demo.faults} == {"relay", "pause", "kill", "speed", "instruction"}


def test_scenario_chantiers_conversation_sans_panne_motrice():
    """T139 : le scénario des séances de conversation ne porte AUCUNE panne motrice (ni relais,
    ni vitesse, ni kill, ni route_driver). Liste gravée des 10 pannes restantes."""
    from didier_rehearsal.scenario import load_scenario
    f = PKG / "config" / "scenarios" / "chantiers-conversation.yaml"
    sc = load_scenario(yaml.safe_load(f.read_text(encoding="utf-8")))
    assert sc.name == "chantiers-conversation" and sc.seed == 0 and sc.duration_s == 900.0
    assert sorted(x.id for x in sc.faults) == sorted([
        "visage_fige", "ruban_noir", "bras_en_greve", "sequence_bloquee", "regard_fige",
        "latence_pi", "contresens", "sourd", "muet", "parle_au_bus"])
    assert {x.type for x in sc.faults} == {"pause", "chat"}
    texte = f.read_text(encoding="utf-8")
    for motrice in ("route_driver", "cmd_vel_follow", "type: speed", "type: relay", "type: kill"):
        assert motrice not in texte.replace("# ", "#").split("faults:")[1], motrice


def test_aucun_import_du_coeur():
    """Aucune dépendance vers didier_core.* : un import du cœur (robot_config, matériel…) ferait
    dépendre la sim du robot réel. Le journal JSONL, seul import permis jusqu'à L5-2b, vit dans
    theatre_contrats.journal."""
    import re
    for path in sorted((PKG / "didier_rehearsal").glob("*.py")):
        m = re.search(r"^\s*(?:from|import)\s+(didier_core\b|robot\b)", path.read_text(encoding="utf-8"), re.M)
        assert m is None, (path.name, m and m.group(0))


def test_garde_fou_domaine():
    from didier_rehearsal.contracts import SIM_DOMAIN_ID, check_domain
    assert SIM_DOMAIN_ID == 43
    assert check_domain({"ROS_DOMAIN_ID": "43"}) == 43
    for env in ({}, {"ROS_DOMAIN_ID": "42"}, {"ROS_DOMAIN_ID": "0"}, {"ROS_DOMAIN_ID": "abc"}):
        with pytest.raises(RuntimeError) as exc:
            check_domain(env)
        assert "42 est le vrai robot" in str(exc.value)
    # Gravé COMPLET (lot R3 : instruction 0 -> 120, chat 60 — étude §13.4 ; `lubie` supprimée
    # en L5-3b, T55).
    assert contracts.FAULT_MAX_DURATION_S == {"relay": 60.0, "pause": 30.0, "kill": 0.0,
                                              "speed": 120.0, "instruction": 120.0,
                                              "chat": 60.0}


def test_launch_off_par_defaut():
    launch = (PKG / "launch" / "rehearsal.launch.py").read_text(encoding="utf-8")
    assert 'DeclareLaunchArgument("enabled", default_value="false"' in launch
    # le régisseur ne démarre un scénario que sur "start" (autostart false)
    assert 'DeclareLaunchArgument("autostart", default_value="false"' in launch
    # route_driver publie vers l'amont du relais (remap), jamais directement
    assert '("cmd_vel_follow", "cmd_vel_follow_raw")' in launch


# --- Lot R3 « chantiers » (étude §13) ---------------------------------------------

# Ordre RÉEL de la marche Nefs -> Mail -> quai des Antilles -> Titan (§13.3).
CHANTIERS_POI = (
    "nefs", "elephant", "carrousel", "table_basse", "poster_bizarre", "poubelle_tri",
    "pigeon", "banc", "flaque", "terrasse", "grue_jaune", "cale", "velo_cadenas",
    "panneau_info", "rails", "lampadaire", "anneaux", "bollard", "loire", "plot_chantier",
    "chien", "caisse_bois", "hangar_bananes", "tas_de_sable", "horloge_arretee",
    "bouche_incendie", "pelouse", "conteneur_rouge", "tag_mur", "titan_grise",
)

# Les 20 bugs du §13.5 : id -> (type, durée, params validés). Recopiés du tableau.
CHANTIERS_BUGS = {
    "liaison": ("pause", 5.0, {"process": "route_driver"}),
    "arret_net": ("relay", 6.0, {"relay": "cmd_vel_follow", "op": "zero"}),
    "pause_syndicale": ("relay", 4.0, {"relay": "cmd_vel_follow", "op": "freeze"}),
    "acoups": ("relay", 10.0, {"relay": "cmd_vel_follow", "op": "drop", "p": 0.7}),
    "retard": ("relay", 10.0, {"relay": "cmd_vel_follow", "op": "delay", "delay_ms": 800}),  # T149 : à 1500, cap instable (±42°)
    "batterie": ("speed", 20.0, {"value": 0.4, "restore": 1.0}),
    "fader_mort": ("speed", 8.0, {"value": 0.0, "restore": 1.0}),
    "emballement": ("speed", 6.0, {"value": 1.0, "restore": 1.0}),
    "visage_fige": ("pause", 6.0, {"process": "face_sim"}),
    "ruban_noir": ("pause", 6.0, {"process": "leds_sim_node"}),
    "bras_en_greve": ("pause", 8.0, {"process": "servos_sim_node"}),
    "sequence_bloquee": ("pause", 8.0, {"process": "animations_node"}),
    "regard_fige": ("pause", 8.0, {"process": "gaze_follower"}),
    "reboot": ("kill", 0.0, {"process": "route_driver", "reenable": True}),
    "reboot_sans_reprise": ("kill", 0.0, {"process": "route_driver", "reenable": False}),
    "latence_pi": ("chat", 40.0, {"op": "delay", "params": {"delay_ms": 6000}}),
    "contresens": ("chat", 30.0, {"op": "garble", "params": {}}),
    "sourd": ("chat", 20.0, {"op": "deaf", "params": {}}),
    "muet": ("chat", 20.0, {"op": "mute", "params": {}}),
    "parle_au_bus": ("chat", 0.0, {"op": "phantom",
                                   "params": {"text": "Sous-titres réalisés par la communauté d'Amara.org"}}),
}


def _yaml(*parts):
    return yaml.safe_load((PKG.joinpath(*parts)).read_text(encoding="utf-8"))


def test_topics_et_ops_partages_avec_chat_node():
    assert contracts.INSTRUCTION_TOPIC == "chat_instruction"
    assert contracts.CHAT_FAULT_TOPIC == "rehearsal/chat_fault"
    assert contracts.CHAT_FAULT_OPS == ("pass", "delay", "garble", "deaf", "mute", "phantom")
    # L5-2b : poi_event et chat_move au contrat seul (theatre_contrats.topics).
    assert topics.REHEARSAL_POI_EVENT == "rehearsal/poi_event"
    # Lot I1 : même littéral que CHAT_MOVE_TOPIC de chat_node (dépôt vision).
    assert topics.REHEARSAL_CHAT_MOVE == "rehearsal/chat_move"


def test_s1_origines_et_marche_gravees_des_deux_cotes():
    """Lot S1 (25/11) : origines et ordres de marche, littéraux GRAVÉS ici et relus dans la
    bouche (didier_vision/ai/outils.py depuis S4-a, qui n'importe pas ce package)."""
    assert chat_move.CHAT_MOVE_ORIGINES == ("david", "didier")
    assert (chat_move.CHAT_MOVE_STOP, chat_move.CHAT_MOVE_GO, chat_move.CHAT_MOVE_PAUSE) == ("stop", "go", "pause")
    src = (pathlib.Path(__file__).resolve().parents[4] / "packages" / "didier_vision" / "didier_vision" / "ai"
           / "outils.py").read_text(encoding="utf-8")
    for ligne in ('ORIGINE_DAVID = "david"', 'ORIGINE_DIDIER = "didier"', 'PAUSE_CMD = "pause"'):
        assert f"\n{ligne}\n" in src, ligne


def test_objet_de_la_pause_grave_des_deux_cotes():
    """28/11 (fumée conversation, scène D) : champ optionnel « objet » de la pause, écrit par la
    bouche (outils.PAUSE_OBJET depuis S4-a), lu par le sélecteur (relais.PAUSE_OBJET)."""
    assert chat_move.CHAT_MOVE_PAUSE_OBJET == "objet"
    src = (pathlib.Path(__file__).resolve().parents[4] / "packages" / "didier_vision" / "didier_vision" / "ai"
           / "outils.py").read_text(encoding="utf-8")
    assert '\nPAUSE_OBJET = "objet"\n' in src
    # La pause qui nomme un objet reste une pause pour la lecture unique (régisseur, relais).
    assert chat_move.lire_chat_move({"cmd": "pause", "origine": "david", "objet": "banc"}) == ("pause", "david")


def test_champs_s4b_graves_des_deux_cotes():
    """Lot S4-b (09/12) : côté du regard (« cote » de la pause, T100), numéro de demande (« n »,
    T105) et pivot porté par la réponse à une pause (« geste », T95) — écrits ou lus par la bouche
    en littéral (outils.py), lus ou écrits par le sélecteur depuis le contrat."""
    assert (chat_move.CHAT_MOVE_PAUSE_COTE, chat_move.CHAT_MOVE_NUMERO, chat_move.CHAT_MOVE_REPLY_GESTE) == (
        "cote", "n", "geste")
    src = (pathlib.Path(__file__).resolve().parents[4] / "packages" / "didier_vision" / "didier_vision" / "ai"
           / "outils.py").read_text(encoding="utf-8")
    for ligne in ('PAUSE_COTE = "cote"', 'NUMERO = "n"', 'REPONSE_GESTE = "geste"'):
        assert f"\n{ligne}\n" in src, ligne
    # Les côtés que la bouche écrit sont ceux que le sélecteur lit (« moi » = « personne »).
    assert chat_move.CHAT_MOVE_PAUSE_COTES == ("gauche", "droite", "devant", "personne")
    assert ('REGARD_COTES = {"gauche": "gauche", "droite": "droite", "devant": "devant", "moi": "personne"}'
            in src)


def test_itineraire_chantiers():
    route = load_route(_yaml("config", "chantiers.yaml"))
    assert route.name == "nefs-titan-grise"
    assert tuple(p.name for p in route.pois) == CHANTIERS_POI
    for p in route.pois:
        assert p.lubie.strip(), p.name                   # la consigne part telle quelle au chat
        assert p.fermeture.strip(), p.name
    # le but : la polyligne finit au pied de la Titan grise (dans son rayon)
    titan = route.pois[-1]
    x, y = route.waypoints[-1]
    assert titan.radius == 6.0 and (x - titan.x) ** 2 + (y - titan.y) ** 2 < titan.radius ** 2


def test_scenario_chantiers_20_bugs():
    """L5-3b (T55, décidé le 05/12) : les 30 lubies écrites et leurs déclencheurs POI sont
    supprimés ; le scénario ne porte plus que les 20 bugs, tous à instant tiré."""
    from didier_rehearsal.scenario import load_scenario
    data = _yaml("config", "scenarios", "chantiers.yaml")
    assert (data["name"], data["seed"], data["duration_s"]) == ("chantiers", 0, 900)
    raw_bugs = data["faults"]
    assert [f["id"] for f in raw_bugs] == list(CHANTIERS_BUGS)
    assert all(f["t"] == "random" for f in raw_bugs)
    sc = load_scenario(data)
    bugs = {f.id: (f.type, f.duration_s, f.params) for f in sc.faults}
    assert bugs == CHANTIERS_BUGS


def test_launch_passe_l_itineraire_au_regisseur():
    launch = (PKG / "launch" / "rehearsal.launch.py").read_text(encoding="utf-8")
    director = launch.split('executable="director"')[1]
    assert '"route_file": route_file' in director


def test_launch_passe_la_vitesse_initiale_au_regisseur_et_seuil_du_fader():
    """Revue R3 (14/10) : le régisseur rend la vitesse du launch tant qu'aucun
    fader n'a parlé — la MÊME substitution que route_driver, sinon les deux
    divergent dès `speed:=0.3`. Seuil de fermeture au fader gravé."""
    launch = (PKG / "launch" / "rehearsal.launch.py").read_text(encoding="utf-8")
    route_driver, director = launch.split('executable="route_driver"')[1].split('executable="director"')
    attendu = '"speed": ParameterValue(LaunchConfiguration("speed"), value_type=float)'
    assert attendu in route_driver and attendu in director
    assert contracts.EXTERNAL_SPEED_DELTA == 0.05


def _appels(src, nom):
    import ast
    return [c for c in ast.walk(ast.parse(src)) if isinstance(c, ast.Call) and getattr(c.func, "id", "") == nom]


def test_launch_le_regisseur_ecoute_le_selecteur_et_de_la_bouche_le_seul_stop_de_david():
    """Lot L5-3 (un seul chemin de décision, décision du 02/11 « le sélecteur seul décideur du
    corps ») : plus d'argument `jeu`, plus de condition ; UN régisseur, qui écoute jeu/chat_move
    (le sélecteur) et, de rehearsal/chat_move (la bouche en direct), le seul « stop » de David, rien
    d'autre (T190 ; ce qui y est ignoré : didier_rehearsal/test/test_stop_direct.py) — PAR DÉFAUT dans le nœud, sans
    remap ni paramètre dans le launch (L5-3b : plus de paramètre `jeu` du tout) : un
    `ros2 run` seul se comporte pareil. Et ce launch ne démarre plus jeu_node : c'est le launch
    du sélecteur qui l'inclut (cycle de lancement supprimé)."""
    import ast
    import inspect
    from didier_rehearsal.director import Director
    from theatre_contrats.topics import JEU_CHAT_MOVE
    arbre = ast.parse((PKG / "didier_rehearsal" / "director_node.py").read_text(encoding="utf-8"))
    appels = [c for c in ast.walk(arbre) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)]
    # L'ordre de marche arrive par jeu/chat_move ; la bouche n'a qu'un abonnement, celui du stop de David.
    [ecoute] = [c.args[1].attr for c in appels if c.func.attr == "create_subscription"
                and getattr(c.args[2], "attr", "") == "_on_chat_move"]
    assert ecoute == "JEU_CHAT_MOVE"
    assert [getattr(c.args[2], "attr", "") for c in appels if c.func.attr == "create_subscription"
            and getattr(c.args[1], "attr", "") == "REHEARSAL_CHAT_MOVE"] == ["_on_stop_direct"]
    # L5-3b (T55) : le paramètre `jeu`, qui ne faisait plus que sauter les lubies du scénario,
    # est supprimé du nœud et de l'ordonnanceur.
    assert "jeu" not in [ast.literal_eval(c.args[0]) for c in appels if c.func.attr == "declare_parameter"]
    assert "jeu" not in inspect.signature(Director).parameters
    assert JEU_CHAT_MOVE == "jeu/chat_move"
    src = (PKG / "launch" / "rehearsal.launch.py").read_text(encoding="utf-8")
    declares = {c.args[0].value for c in _appels(src, "DeclareLaunchArgument")}
    assert "jeu" not in declares
    assert "IfCondition" not in src and "UnlessCondition" not in src and "condition=" not in src
    noeuds = {k.value.value: {kk.arg: kk.value for kk in c.keywords}
              for c in _appels(src, "Node") for k in c.keywords if k.arg == "executable"}
    assert set(noeuds) == {"route_driver", "fault_relay", "director"}
    assert all(ast.literal_eval(kw["package"]) == "didier_rehearsal" for kw in noeuds.values())
    director = noeuds["director"]
    assert "remappings" not in director
    params = {ast.literal_eval(k) for k in director["parameters"].elts[0].keys}
    assert "jeu" not in params


def test_launch_du_jeu_inclut_la_repetition_et_demarre_le_selecteur():
    """Revue A1 (bloquant 2), tenu par L5-3 : de la bouche, le régisseur n'écoute que le stop de
    David (T190), donc jamais de régisseur sans jeu_node. Le seul launch qui démarre le régisseur est celui du sélecteur :
    il inclut rehearsal.launch.py ET démarre jeu_node (respawn)."""
    import ast
    src = (PACKAGES / "didier_jeu" / "launch" / "jeu.launch.py").read_text(encoding="utf-8")
    [inclus] = _appels(src, "IncludeLaunchDescription")
    [chemin] = [c for c in ast.walk(inclus) if isinstance(c, ast.Call) and getattr(c.func, "id", "") == "PathJoinSubstitution"]
    partage, *reste = chemin.args[0].elts
    assert (partage.func.id, ast.literal_eval(partage.args[0])) == ("FindPackageShare", "didier_rehearsal")
    assert [ast.literal_eval(e) for e in reste] == ["launch", "rehearsal.launch.py"]
    [noeud] = _appels(src, "Node")
    kw = {k.arg: ast.literal_eval(k.value) for k in noeud.keywords}
    assert (kw["package"], kw["executable"]) == ("didier_jeu", "jeu_node")
    assert kw["respawn"] is True and kw["respawn_delay"] == 2.0
    # Aucune condition nulle part (inclusion, groupe, jeu_node) : les deux partent ensemble, toujours.
    assert [k.arg for c in ast.walk(ast.parse(src)) if isinstance(c, ast.Call)
            for k in c.keywords if k.arg == "condition"] == []
    assert "IfCondition" not in src and "UnlessCondition" not in src


# Balayage anti-contournement : tout le dépôt hors legacy/ (archives) et docs/ (récits datés), à la
# racine seulement ; partout, ni dépôt git, ni venv, ni cache, ni sortie de colcon.
_RACINE_IGNOREE = {"legacy", "docs", ".git"}
_DOSSIERS_IGNORES = {".venv", "__pycache__", "node_modules", "build", "install", "log"}
_SUFFIXES_TEXTE = {".sh", ".py", ".yml", ".yaml", ".toml", ".md", ".html", ".js", ".json", ".txt", ".cfg", ".xml", ""}


def _fichiers_du_depot():
    import os
    racine = PACKAGES.parent
    for dossier, sous, noms in os.walk(racine):
        ignores = _DOSSIERS_IGNORES | (_RACINE_IGNOREE if pathlib.Path(dossier) == racine else set())
        sous[:] = [d for d in sous if d not in ignores]
        for nom in noms:
            f = pathlib.Path(dossier, nom)
            if f.suffix in _SUFFIXES_TEXTE and f.stat().st_size < 2_000_000:
                yield f


def test_aucun_appelant_ne_lance_le_regisseur_sans_le_selecteur():
    """L5-3 : partout hors legacy/ et docs/ (machines, packages, deploy, atelier, .github, README,
    tests), le régisseur part TOUJOURS par `ros2 launch didier_jeu jeu.launch.py` : ni
    rehearsal.launch.py seul, ni `ros2 run didier_rehearsal director`, ni un autre launch qui
    déclare son propre Node du régisseur (il écouterait jeu/chat_move sans personne pour le
    publier : ni le « go » de la bouche ni un geste n'arriveraient)."""
    import ast
    import re
    seul = re.compile(r"ros2 launch didier_rehearsal\b|ros2 run didier_rehearsal director\b|\bjeu:=")
    autorise = PKG / "launch" / "rehearsal.launch.py"
    ici = pathlib.Path(__file__).resolve()
    fautifs = []
    for f in _fichiers_du_depot():
        if f.resolve() == ici:
            continue
        src = f.read_text(encoding="utf-8", errors="replace")
        if seul.search(src):
            fautifs.append(str(f))
        if f.suffix == ".py" and f.resolve() != autorise.resolve() and '"director"' in src:
            for c in _appels_node(src):
                kw = {k.arg: k.value for k in c.keywords if isinstance(k.value, ast.Constant)}
                if (getattr(kw.get("package"), "value", None), getattr(kw.get("executable"), "value", None)) \
                        == ("didier_rehearsal", "director"):
                    fautifs.append(f"{f} (Node du régisseur)")
    assert fautifs == []


def _appels_node(src):
    """Appels `Node(...)` ou `<module>.Node(...)` d'un source Python (illisible = aucun)."""
    import ast
    try:
        arbre = ast.parse(src)
    except SyntaxError:
        return []
    return [c for c in ast.walk(arbre) if isinstance(c, ast.Call)
            and (getattr(c.func, "id", None) == "Node" or getattr(c.func, "attr", None) == "Node")]
