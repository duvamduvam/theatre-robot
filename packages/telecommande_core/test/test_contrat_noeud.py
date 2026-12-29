"""Geste G6 : contrat du nœud telecommande (spec L4 §5) — noms, types, QoS GRAVÉS, formes des messages
COMPARÉES à celles de la page scène et du corps sûr ; liste des `if` du nœud ; launch au namespace
absolu. Le nœud et le launch importent rclpy / launch : on lit leur SOURCE (AST), motif de
didier_corps_sur/test/test_contrat_node.py."""
import ast

from conftest import MONO, PKG
from telecommande_core import contrat

NOEUD = PKG / "telecommande_core" / "noeud.py"
LAUNCH = PKG / "launch" / "telecommande.launch.py"
GABARIT = MONO / "packages" / "theatre_gabarit" / "theatre_gabarit"
SCENE_JS = MONO / "packages" / "didier_web" / "static" / "scene_jeu.js"   # envoyerJeu (L5-7c)


def _src(p):
    return p.read_text(encoding="utf-8")


def test_noms_graves():
    assert (contrat.NOM_APPAREIL, contrat.NOM_NOEUD) == ("telecommande", "telecommande")
    assert (contrat.ETAT, contrat.SIM_TOUCHER, contrat.SIM_MANCHE, contrat.SIM_FIGER, contrat.DIAGNOSTICS) == (
        "telecommande/etat", "telecommande/sim/toucher", "telecommande/sim/manche", "telecommande/sim/figer",
        "diagnostics")
    assert contrat.TOPICS == ("telecommande/etat", "telecommande/sim/toucher", "telecommande/sim/manche",
                              "telecommande/sim/figer", "diagnostics")
    assert contrat.PUBLIES == ("audio", "animation", "jeu/console", "rehearsal/cmd", "designate",
                               "cmd_vel_remote", "ticket", "robot_lights")
    assert contrat.LUS == ("corps/etat", "rehearsal/state", "scene/objets", "catalogue", "jeu/intention")
    assert contrat.ROUES_BATTEMENT == "roues/battement"               # L4d-1a : la liaison


def test_noms_venus_de_theatre_contrats():
    from theatre_contrats import appareils, topics
    assert contrat.ETAT == topics.TELECOMMANDE_ETAT == appareils.REGISTRE["telecommande"]["etat"]
    assert appareils.REGISTRE["telecommande"]["ordres"] == {}        # aucun ordre : elle écrit chez les autres
    assert (contrat.AUDIO, contrat.ANIMATION, contrat.JEU_CONSOLE, contrat.REHEARSAL_CMD, contrat.DESIGNATE,
            contrat.CMD_VEL_REMOTE, contrat.TICKET, contrat.ROBOT_LIGHTS) == (
        topics.AUDIO, topics.ANIMATION, topics.JEU_CONSOLE, topics.REHEARSAL_CMD, topics.DESIGNATE,
        topics.CMD_VEL_REMOTE, topics.TICKET, topics.ROBOT_LIGHTS)
    assert (contrat.SIM_MANCHE, contrat.SIM_FIGER) == (topics.TELECOMMANDE_SIM_MANCHE, topics.TELECOMMANDE_SIM_FIGER)
    assert contrat.ROUES_BATTEMENT == topics.ROUES_BATTEMENT


def test_types_graves():
    st = "theatre_interfaces/msg/StringTime"
    assert contrat.TYPES == {
        "telecommande/etat": st, "telecommande/sim/toucher": st, "telecommande/sim/manche": st,
        "telecommande/sim/figer": st, "diagnostics": "diagnostic_msgs/msg/DiagnosticArray",
        "audio": st, "animation": st, "jeu/console": st, "rehearsal/cmd": st, "designate": st,
        "cmd_vel_remote": "geometry_msgs/msg/Twist",
        "ticket": st, "robot_lights": st, "corps/etat": st, "rehearsal/state": st, "scene/objets": st, "catalogue": st, "jeu/intention": st,
        "roues/battement": "std_msgs/msg/Empty"}


def test_qos_gravees_et_celles_du_gabarit_et_de_ros():
    assert contrat.QOS == {
        "telecommande/etat": (True, 1, True), "telecommande/sim/toucher": (True, 10, False),
        "telecommande/sim/manche": (True, 10, False), "telecommande/sim/figer": (True, 10, False),
        "diagnostics": (True, 10, False), "cmd_vel_remote": (True, 10, False), "audio": (True, 10, False), "animation": (True, 10, False),
        "jeu/console": (True, 10, False), "rehearsal/cmd": (True, 10, False), "designate": (True, 10, False),
        "ticket": (True, 10, False),
        "robot_lights": (True, 10, False), "corps/etat": (True, 1, True), "rehearsal/state": (True, 1, True), "scene/objets": (True, 1, True),
        "catalogue": (True, 1, True), "jeu/intention": (True, 1, True), "roues/battement": (False, 1, False)}
    noeud = _src(GABARIT / "noeud.py")
    assert "_sur_message, qos.volatile(10))" in noeud            # l'ordre de sim : volatile(10)
    assert 'appareils.REGISTRE[self.appareil]["etat"], qos.latched())' in noeud
    assert "create_publisher(DiagnosticArray, DIAGNOSTICS, 10)" in noeud
    ros = _src(PKG / "telecommande_core" / "ros.py")
    assert "qos.volatile(10))" in ros and "qos.latched())" in ros
    assert "create_publisher(Twist, contrat.CMD_VEL_REMOTE, qos.volatile(10))" in ros
    # D23 : aucun éditeur Empty (plus de `superviseur/battement`) ; L4d-1a : UN abonnement Empty best
    # effort, profondeur 1, à `roues/battement` — la QoS de son éditeur, twist_deadman (didier_drive).
    assert "create_publisher(Empty" not in ros
    assert ("ros.create_subscription(Empty, contrat.ROUES_BATTEMENT, lambda msg: rappel(horloge_ms()), "
            "QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))") in " ".join(ros.split())
    deadman = _src(MONO / "packages" / "didier_drive" / "didier_drive" / "twist_deadman_node.py")
    assert "Empty, BATTEMENT_TOPIC, QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))" in deadman


def test_aucun_signal_de_presence_d23():
    """D23, décision de David du 30/11 : ni `superviseur/battement` (le corps sûr l'écoute toujours,
    `exige: false` partout) ni `presence` dans jeu/console. La page scène garde le sien (D23 ne vise
    que la télécommande)."""
    from theatre_contrats import topics
    assert topics.SUPERVISEUR_BATTEMENT not in contrat.PUBLIES and not hasattr(contrat, "BATTEMENT")
    assert "presence" not in _src(PKG / "telecommande_core" / "logique.py").replace('{"presence": true}', "")


def test_les_lus_sont_latches_comme_leurs_ecrivains():
    """Latché des DEUX côtés (piège du 12/07) : les écrivains de ces cinq topics les publient latchés."""
    from theatre_contrats import topics
    sources = {"corps/etat": topics.CORPS_ETAT, "scene/objets": topics.SCENE_OBJETS,
               "catalogue": topics.CATALOGUE, "jeu/intention": topics.JEU_INTENTION,
               "rehearsal/state": topics.REHEARSAL_STATE}
    assert set(sources.values()) == set(contrat.LUS)
    ecrivains = {"corps/etat": "didier_jeu/didier_jeu/jeu_node.py",
                 "scene/objets": "didier_perception/didier_perception/objets_node.py",
                 "catalogue": "didier_web/didier_web/catalogue_node.py",
                 "jeu/intention": "didier_jeu/didier_jeu/jeu_node.py",
                 "rehearsal/state": "didier_rehearsal/didier_rehearsal/director_node.py"}
    for topic, fichier in ecrivains.items():
        assert "latched()" in _src(MONO / "packages" / fichier) or "TRANSIENT_LOCAL" in _src(MONO / "packages" / fichier), topic


def test_les_messages_sont_ceux_de_la_page_scene():
    """Les payloads de jeu/console de la télécommande sont ceux de scene.js SANS `presence` (D23 : la
    page garde la sienne, la télécommande n'en émet plus), et les arrêts ceux du pont."""
    js = _src(SCENE_JS)
    assert "const ordre = { cmd: cmd, presence: true };" in js
    assert 'ordre.cible = $("jeu-cible-va-la").value;' in js and "ordre.cible = jeu.intention.cible;" in js
    assert 'envoyerCmd("jeu/console", { presence: true });' in js
    from didier_web.web_protocol import stop_all_commands
    assert ("audio", "stop") in stop_all_commands() and ("animation", False) in stop_all_commands()


def test_go_de_la_page_lance_les_memes_seances_que_la_telecommande():
    """T114 : le GO de la page scène lance la séance dans les mêmes états que celui de la télécommande
    (theatre_contrats.seance.LANCEES_PAR_GO), valeurs gravées : attente et terminée."""
    import re
    from theatre_contrats import seance
    assert seance.LANCEES_PAR_GO == ("attente", "terminee")
    bloc = re.search(r'if \(cmd === "go" && \(([^)]*)\)\) \{(.*?)\n  \}', _src(SCENE_JS), re.S)
    assert tuple(re.findall(r'state\.seance === "(\w+)"', bloc.group(1))) == seance.LANCEES_PAR_GO
    assert bloc.group(2).rstrip().endswith('envoyerCmd("rehearsal/cmd", "start");')


def test_ticket_est_celui_que_le_pont_ecoute():
    """L4c : le pont web s'abonne à `ticket` en volatile(10), la QoS de l'éditeur (ros.py)."""
    pont = _src(MONO / "packages" / "didier_web" / "didier_web" / "web_bridge_node.py")
    assert "create_subscription(StringTime, contrats_topics.TICKET, self._on_ticket, qos.volatile(10))" in pont
    assert contrat.QOS[contrat.TICKET] == (True, 10, False) and contrat.TICKET == "ticket"


def test_robot_lights_est_celui_que_le_ruban_ecoute():
    """T8 : `robot_lights` existe côté robot (lights_node, StringTime, profondeur 10) et une valeur
    {"brightness": x} n'y règle que la luminosité du ruban, visage et corps compris."""
    lights = _src(MONO / "packages" / "didier_core" / "didier_core" / "nodes" / "lights_node.py")
    assert "StringTime, ROBOT_LIGHTS, self.lights_callback, 10)" in lights
    assert "global_strip=pixels" in lights and "strip=pixels)" in lights      # un seul ruban
    actions = _src(MONO / "packages" / "didier_core" / "didier_core" / "actions" / "lights.py")
    assert "self.global_strip.brightness = float(msg[self.light_type][BRIGHTNESS])" in actions
    assert contrat.ROBOT_LIGHTS == "robot_lights"


def test_designate_est_celui_que_le_suivi_ecoute():
    """Le topic existe déjà côté vision (StringTime, abonné volatile de profondeur 10, « on » / « off »
    en JSON ou brut) : la télécommande l'écrit tel quel, elle n'en crée aucun."""
    suivi = _src(MONO / "packages" / "didier_vision" / "didier_vision" / "nodes" / "person_tracker_node.py")
    assert "self.create_subscription(StringTime, DESIGNATE_TOPIC, self._on_designate, 10)" in suivi
    assert contrat.DESIGNATE == "designate"


def test_aucune_regle_dans_le_noeud():
    tests = [ast.unparse(n.test) for n in ast.walk(ast.parse(_src(NOEUD))) if isinstance(n, (ast.If, ast.IfExp))]
    assert tests == ["__name__ == '__main__'"]


def test_le_noeud_passe_son_domaine_a_la_logique():
    """La pastille « SIM » (T219) lit le domaine du processus, celui où partent les Twist."""
    assert 'domaine=os.environ.get("ROS_DOMAIN_ID"))' in _src(NOEUD)


def test_trois_abonnements_de_sim_et_cinq_lectures_du_robot():
    appels = [ast.unparse(n) for n in ast.walk(ast.parse(_src(NOEUD)))
              if isinstance(n, ast.Call) and ast.unparse(n.func) in ("app.abonner", "app.abonner_sim", "ros.lire")]
    # D42 (L5-1b) : les trois entrées d'essai par `abonner_sim`, créées avec le pilote sim seulement
    # (gravé dans theatre_gabarit/test/test_bibliotheque.py) ; aucun `app.abonner` ordinaire.
    assert appels == [
        "app.abonner_sim(contrat.SIM_TOUCHER, regles.toucher_sim)",
        "app.abonner_sim(contrat.SIM_MANCHE, regles.manche_sim)",
        "app.abonner_sim(contrat.SIM_FIGER, regles.figer_sim)",
        "ros.lire(app.ros, {contrat.CORPS_ETAT: regles.corps, contrat.REHEARSAL_STATE: regles.seance, "
        "contrat.SCENE_OBJETS: regles.objets, contrat.CATALOGUE: regles.catalogue, "
        "contrat.JEU_INTENTION: regles.intention}, maintenant_ms)"]
    assert "ros.ecouter_battement(app.ros, regles.battement, maintenant_ms)" in _src(NOEUD)
    assert "use_sim_time" not in _src(NOEUD)


def test_launch_par_le_gabarit_namespace_absolu():
    appel = [ast.unparse(n) for n in ast.walk(ast.parse(_src(LAUNCH)))
             if isinstance(n, ast.Call) and ast.unparse(n.func) == "groupe_appareil"]
    assert appel == ["groupe_appareil('telecommande_core', 'telecommande_node', 'telecommande', "
                     "config_defaut('telecommande', 'telecommande'))"]
    lancement = _src(GABARIT / "lancement.py")
    assert 'PushRosNamespace(["/", LaunchConfiguration("robot_name")])' in lancement
    assert 'DeclareLaunchArgument("pilote", default_value="materiel"' in lancement
    assert "use_sim_time" not in _src(LAUNCH)


def test_executable_config_par_defaut_et_polices_embarquees():
    setup = _src(PKG / "setup.py")
    assert "'telecommande_node = telecommande_core.noeud:main'" in setup
    assert "package_data={'telecommande_core': ['polices/*']}" in setup
    from theatre_gabarit.lancement import config_defaut
    assert config_defaut("telecommande", "telecommande") == "/home/ros2_ws/src/telecommande/conf/telecommande.yaml"
    assert sorted(p.name for p in (PKG / "telecommande_core" / "polices").iterdir()) == [
        "LICENCE-UBUNTU.txt", "UbuntuSans.ttf", "UbuntuSansMono.ttf"]


def test_la_telecommande_importe_les_quatre_modules_du_gabarit():
    """Règle d'émergence (spec L3 décision 2) : chaque appareil utilise les 4 modules."""
    sources = "\n".join(_src(p) for p in PKG.rglob("*.py") if "__pycache__" not in p.parts)
    for module in ("noeud", "pilotes", "lancement", "essais"):
        assert f"theatre_gabarit.{module} import" in sources or f"from theatre_gabarit import {module}" in sources, module


def test_la_logique_n_importe_ni_pillow_ni_ros():
    """logique.py est PURE (stdlib + contrats purs) : le dessin est dans ecran.py, à l'appel."""
    arbre = ast.parse(_src(PKG / "telecommande_core" / "logique.py"))
    racines = {a.name.split(".")[0] for n in ast.walk(arbre) if isinstance(n, ast.Import) for a in n.names}
    racines |= {n.module.split(".")[0] for n in ast.walk(arbre) if isinstance(n, ast.ImportFrom) and n.module}
    assert racines == {"json", "math", "time", "theatre_contrats", "telecommande_core"}
    ecran = _src(PKG / "telecommande_core" / "ecran.py")
    assert not any(l.startswith(("import PIL", "from PIL")) for l in ecran.splitlines())


def test_cmd_vel_remote_est_l_entree_remote_du_mux_priorite_100_delai_0_5():
    """Chaîne gravée avec didier_drive/config/twist_mux.yaml (lu, jamais modifié par L4b) : la
    télécommande publie sur l'entrée `remote`, priorité 100, délai 0,5 s, hors corps sûr."""
    import yaml
    mux = yaml.safe_load((MONO / "packages" / "didier_drive" / "config" / "twist_mux.yaml").read_text(encoding="utf-8"))
    remote = mux["twist_mux"]["ros__parameters"]["topics"]["remote"]
    assert remote == {"topic": "cmd_vel_remote", "timeout": 0.5, "priority": 100} and contrat.CMD_VEL_REMOTE == remote["topic"]
