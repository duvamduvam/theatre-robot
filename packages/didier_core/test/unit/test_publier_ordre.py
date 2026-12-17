"""publier_ordre.py (D29, sim) : l'ordre part quand TOUS les abonnés en découverte sont appariés.

Vécu le 14/12 : `route on` publié dès le premier abonné découvert (le régisseur), route_driver
apparié une seconde plus tard ne l'a jamais reçu — Didier à x = 0 toute l'épreuve chantiers.
"""
import importlib.util
import pathlib
import sys
import time
import types

SCRIPT = pathlib.Path(__file__).resolve().parents[4] / "machines" / "sim" / "publier_ordre.py"


def _module():
    # rclpy n'est pas dans le venv des tests : seul Duration est importé au chargement.
    faux = types.ModuleType("rclpy.duration")
    faux.Duration = lambda seconds: seconds
    sys.modules.setdefault("rclpy", types.ModuleType("rclpy"))
    sys.modules.setdefault("rclpy.duration", faux)
    spec = importlib.util.spec_from_file_location("publier_ordre", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FauxPub:
    """Compte d'abonnés qui évolue avec le temps : [(t_s depuis la création, compte), ...]."""

    topic_name = "/didier/route"

    def __init__(self, paliers):
        self.t0, self.paliers, self.compte_a_l_envoi = time.monotonic(), paliers, None

    def get_subscription_count(self):
        t = time.monotonic() - self.t0
        return max([n for (ts, n) in self.paliers if ts <= t], default=0)

    def publish(self, _message):
        self.compte_a_l_envoi = self.get_subscription_count()

    def wait_for_all_acked(self, _duree):
        return True


def test_ordre_attend_le_second_abonne_en_decouverte():
    po = _module()
    pub = FauxPub([(0.0, 1), (0.15, 2)])   # régisseur tout de suite, route_driver 0,15 s après
    assert po.publier(pub, "on", 2.0, object(), calme=0.3) is None
    assert pub.compte_a_l_envoi == 2


def test_abonne_unique_publie_apres_le_calme():
    po = _module()
    pub = FauxPub([(0.0, 1)])
    debut = time.monotonic()
    assert po.publier(pub, "on", 2.0, object(), calme=0.2) is None
    assert pub.compte_a_l_envoi == 1
    assert 0.2 <= time.monotonic() - debut < 1.0


def test_personne_n_ecoute_echec_explicite():
    po = _module()
    pub = FauxPub([])
    assert po.publier(pub, "on", 0.2, object(), calme=0.1) == "aucun abonné sur /didier/route après 0.2 s"
    assert pub.compte_a_l_envoi is None


def test_t124_les_abonnes_sont_nommes_et_tries():
    """T124 : chaque envoi dit qui l'a reçu (un « start » acquitté sans arriver au régisseur)."""
    po = _module()
    info = lambda ns, nom: types.SimpleNamespace(node_namespace=ns, node_name=nom)
    noeud = types.SimpleNamespace(get_subscriptions_info_by_topic=lambda sujet: {
        "/didier/route": [info("/didier", "route_driver"), info("/didier", "director"), info("/", "pont")],
    }.get(sujet, []))
    assert po.abonnes(noeud, "/didier/route") == ["/didier/director", "/didier/route_driver", "/pont"]
    assert po.abonnes(noeud, "/didier/rehearsal/cmd") == []


def test_t124_destinataires_graves_et_manquants():
    po = _module()
    assert po.DESTINATAIRES == {
        "route": ("route_driver", "director"), "route_speed": ("route_driver", "director"),
        "rehearsal/cmd": ("director",), "rehearsal/chat_move": ("jeu_node",),
        "chat_text": ("chat",), "jeu/console": ("jeu_node",)}
    assert po.manquants(["/didier/web_bridge_node"], ("route_driver", "director")) == ["route_driver", "director"]
    assert po.manquants(["/didier/director", "/didier/web_bridge_node"], ("route_driver", "director")) == ["route_driver"]
    assert po.manquants(["/didier/director", "/didier/route_driver"], ("route_driver", "director")) == []
    assert po.manquants(["/didier/sous_director"], ("director",)) == ["director"]   # nom entier, pas un suffixe
    assert po.manquants([], ()) == []
    assert po.manquants(["/didier/web_bridge_node"], po.DESTINATAIRES["chat_text"]) == ["chat"]   # T128


def test_t124_l_ordre_attend_son_destinataire_meme_apres_le_calme():
    """Vu le 16/12 : le pont web seul abonné pendant plus que le calme ; l'ordre partait sans le régisseur."""
    po = _module()
    pub = FauxPub([(0.0, 1), (0.6, 2)])          # pont web tout de suite, régisseur 0,6 s après
    debut = time.monotonic()
    absents = lambda: [] if time.monotonic() - debut >= 0.6 else ["director"]
    assert po.publier(pub, "start", 3.0, object(), calme=0.2, absents=absents) is None
    assert pub.compte_a_l_envoi == 2


def test_t124_destinataire_jamais_venu_echec_explicite():
    po = _module()
    pub = FauxPub([(0.0, 1)])
    assert po.publier(pub, "start", 0.3, object(), calme=0.1, absents=lambda: ["director"]) == \
        "destinataire absent sur /didier/route après 0.3 s : director"
    assert pub.compte_a_l_envoi is None
