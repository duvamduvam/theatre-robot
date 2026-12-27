"""Contrats du node, lus dans les VRAIS fichiers (le node lui-même importe
rclpy : il n'est jamais importé sur l'hôte)."""
import ast
import pathlib
import re

import pytest

PKG = pathlib.Path(__file__).resolve().parents[1]
MONO = PKG.parents[1]
LEGACY = MONO / "legacy"
NODE = PKG / "didier_jeu" / "jeu_node.py"


def _sources():
    return {p.name: p.read_text(encoding="utf-8") for p in sorted((PKG / "didier_jeu").glob("*.py"))}


def test_aucun_twist_dans_le_package():
    """SÉCURITÉ (spec §1) : le sélecteur n'a AUCUN éditeur de Twist ; il
    demande au régisseur. Aucun module ne mentionne Twist ni un cmd_vel."""
    for nom, src in _sources().items():
        code = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("#"))
        assert "Twist" not in re.sub(r'""".*?"""', "", code, flags=re.S), nom
        assert "cmd_vel" not in code, nom


def test_garde_fou_domaine_avant_rclpy_init():
    """T7 : refus hors 43 AVANT rclpy.init (rien n'est créé sur le domaine 42)."""
    tree = ast.parse(NODE.read_text(encoding="utf-8"))
    main = next(f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "main")
    appels = [ast.unparse(n.value.func) for n in main.body
              if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)]
    assert appels[0] == "check_domain"
    src = ast.unparse(main)
    assert src.index("check_domain(os.environ)") < src.index("rclpy.init(")
    assert "from didier_rehearsal.contracts import" in NODE.read_text(encoding="utf-8")


def test_garde_fou_domaine_refuse_hors_43():
    """Le test existant de didier_rehearsal, réutilisé sur la fonction importée par le node."""
    from didier_rehearsal.contracts import SIM_DOMAIN_ID, check_domain
    assert SIM_DOMAIN_ID == 43
    assert check_domain({"ROS_DOMAIN_ID": "43"}) == 43
    for env in ({}, {"ROS_DOMAIN_ID": "42"}, {"ROS_DOMAIN_ID": "0"}, {"ROS_DOMAIN_ID": "abc"}):
        with pytest.raises(RuntimeError) as exc:
            check_domain(env)
        # Message hérité de didier_rehearsal (« didier_rehearsal refuse de démarrer ») :
        # connu, assumé — une seule définition du garde-fou.
        assert "42 est le vrai robot" in str(exc.value)


def test_topic_look_egal_a_celui_de_gaze_follower():
    src = (MONO / "packages" / "didier_core" / "didier_core" / "nodes" / "gaze_follower_node.py").read_text(encoding="utf-8")
    assert re.search(r'^LOOK_TOPIC = "look"$', src, re.M)
    assert re.search(r'^LOOK_TOPIC = "look"$', NODE.read_text(encoding="utf-8"), re.M)


def test_plus_d_abonnement_au_metteur_en_scene():
    """Lot S1 (25/11) : les mots-clés du metteur en scène sont supprimés — le node n'écoute
    plus chat_situation ni mission_state (avant : leurs littéraux étaient gravés ici)."""
    node = NODE.read_text(encoding="utf-8")
    for litteral in ('"chat_situation"', '"mission_state"', "SITUATION_TOPIC", "MISSION_STATE_TOPIC",
                     "sur_situation", "sur_mission"):
        assert litteral not in node, litteral


def test_le_regisseur_ecoute_ce_que_le_selecteur_publie():
    from theatre_contrats import topics
    # L5-3 : abonnement PAR DÉFAUT du nœud (plus de remap dans le launch). Lu par l'AST : le topic
    # (attribut de theatre_contrats.topics) de chaque create_subscription / create_publisher.
    def topics_de(chemin, methode):
        return [c.args[1].attr for c in ast.walk(ast.parse(chemin.read_text(encoding="utf-8")))
                if isinstance(c, ast.Call) and getattr(c.func, "attr", "") == methode
                and len(c.args) > 1 and isinstance(c.args[1], ast.Attribute)]
    regisseur = MONO / "packages" / "didier_rehearsal" / "didier_rehearsal" / "director_node.py"
    assert "JEU_CHAT_MOVE" in topics_de(regisseur, "create_subscription")
    # La bouche en direct : un seul abonnement, celui qui ne retient que le stop de David (T190).
    directs = [c.args[2].attr for c in ast.walk(ast.parse(regisseur.read_text(encoding="utf-8")))
               if isinstance(c, ast.Call) and getattr(c.func, "attr", "") == "create_subscription"
               and getattr(c.args[1], "attr", "") == "REHEARSAL_CHAT_MOVE"]
    assert directs == ["_on_stop_direct"]
    assert "JEU_CHAT_MOVE" in topics_de(NODE, "create_publisher")
    assert topics.JEU_CHAT_MOVE == "jeu/chat_move"


def test_aucun_import_du_coeur():
    """Aucune dépendance vers didier_core.* : le journal JSONL, seul import permis jusqu'à L5-2b,
    vit dans theatre_contrats.journal."""
    for nom, src in _sources().items():
        m = re.search(r"^\s*(?:from|import)\s+(didier_core\b|robot\b)", src, re.M)
        assert m is None, (nom, m and m.group(0))


def test_modules_purs_sans_ros():
    """Toute la logique s'importe sans ROS (seul jeu_node importe rclpy, dans main)."""
    for nom, src in _sources().items():
        if nom == "jeu_node.py":
            continue
        assert "rclpy" not in src, nom


def test_topic_de_la_parole_entendue_egal_a_celui_de_chat_node():
    src = (MONO / "packages" / "didier_vision" / "didier_vision" / "nodes" / "chat_node.py").read_text(encoding="utf-8")
    assert re.search(r'^CHAT_TRANSCRIPT_TOPIC = "chat_transcript"$', src, re.M)
    assert re.search(r'^TRANSCRIPT_TOPIC = "chat_transcript"$', NODE.read_text(encoding="utf-8"), re.M)
