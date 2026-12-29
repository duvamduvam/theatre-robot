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


# --- Mode flux (T129) : un processus gardé ouvert, découverte payée au premier ordre du topic -------

def _flux(po, paliers_par_topic, noms=("chat",)):
    pubs = {}
    creer = lambda t: pubs.setdefault(t, FauxPub(paliers_par_topic[t]))
    qui = lambda t: [f"/didier/{n}" for n in noms]
    return po.Flux(creer, lambda m: m, qui, delai=2.0), pubs


def test_flux_le_calme_ne_se_paie_qu_au_premier_ordre_du_topic(monkeypatch):
    po = _module()
    monkeypatch.setattr(po, "CALME_S", 0.4)
    flux, pubs = _flux(po, {"chat_text": [(0.0, 1)], "route": [(0.0, 1)]})
    t = time.monotonic()
    assert flux.envoyer("chat_text", '"a"') == {"ok": True, "qui": ["/didier/chat"]}
    assert time.monotonic() - t >= 0.4
    t = time.monotonic()
    assert flux.envoyer("chat_text", '"b"') == {"ok": True, "qui": ["/didier/chat"]}
    assert time.monotonic() - t < 0.2                       # plus de calme : le délai T129
    t = time.monotonic()
    flux.envoyer("route", '"on"')
    assert time.monotonic() - t >= 0.4                      # autre topic : sa propre découverte
    assert len(pubs) == 2


def test_flux_garde_les_destinataires_a_chaque_ordre():
    po = _module()
    flux, pubs = _flux(po, {"chat_text": [(0.0, 1)]}, noms=("web_bridge_node",))
    flux.delai = 0.3
    assert flux.envoyer("chat_text", '"a"') == {"erreur": "destinataire absent sur /didier/route après 0.3 s : chat"}
    assert pubs["chat_text"].compte_a_l_envoi is None       # rien parti sans le nœud `chat`


def test_flux_servir_une_reponse_par_ligne():
    import io
    po = _module()
    flux, _ = _flux(po, {"chat_text": [(0.0, 1)]})
    flux.delai = 0.5
    sortie = io.StringIO()
    po.servir(['{"topic": "chat_text", "msg": "\\"a\\""}\n', "\n", "pas du json\n", '{"msg": 1}\n'], flux, sortie)
    lignes = sortie.getvalue().splitlines()
    assert lignes[0] == '{"ok": true, "qui": ["/didier/chat"]}'
    assert lignes[1].startswith('{"erreur": "ordre illisible : ') and lignes[2].startswith('{"erreur": "ordre illisible : ')
    assert len(lignes) == 3


def test_flux_bat_la_presence_a_2_hz_jusqu_a_la_fin():
    """28/12 : sans ce battement le sélecteur éteint l'impro en 3 s, et la séance synthétique est muette."""
    po = _module()
    assert po.PRESENCE_S == 0.5
    attentes, battements = [], []

    class Fini:
        def wait(self, periode):
            attentes.append(periode)
            return len(attentes) == 3
    po.battre(lambda: battements.append(1), Fini())
    assert len(battements) == 3 and attentes == [0.5, 0.5, 0.5]


def test_flux_la_presence_part_vraiment_et_s_arrete_avec_stdin(monkeypatch, capsys):
    """`main_flux` entier, ROS simulé : le battement part sur jeu/console tant que stdin est ouvert."""
    import types
    po = _module()
    publies, etat = [], {"detruit": False}

    class Pub:
        def __init__(self, sujet):
            self.sujet = sujet

        def publish(self, message):
            assert not etat["detruit"]
            publies.append((self.sujet, message["msg"]))

    noeud = types.SimpleNamespace(create_publisher=lambda type_, sujet, profondeur: Pub(sujet),
                                  destroy_node=lambda: etat.update(detruit=True))
    faux = types.SimpleNamespace(init=lambda: None, create_node=lambda nom: noeud, shutdown=lambda: None)
    monkeypatch.setitem(sys.modules, "rclpy", faux)
    monkeypatch.setitem(sys.modules, "theatre_interfaces", types.ModuleType("theatre_interfaces"))
    monkeypatch.setitem(sys.modules, "theatre_interfaces.msg", types.SimpleNamespace(StringTime=dict))
    monkeypatch.setattr(po, "servir", lambda *a: time.sleep(0.7))       # stdin ouvert 0,7 s, aucun ordre
    assert po.main_flux(["publier_ordre.py", "--flux", "/didier"]) == 0
    assert publies == [("/didier/jeu/console", '{"presence": true}')] * 2
    time.sleep(0.6)
    assert len(publies) == 2                                           # fini avec la séance
