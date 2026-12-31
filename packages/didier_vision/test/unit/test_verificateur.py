"""Vérificateur de répliques (lot S4-g g-1, didier_vision.ai.verificateur) : porte, message, lecture
stricte, enchaînement. Aucun réseau : le `completer` est un faux. Valeurs attendues gravées en littéral.

T113 (16/12) : deux familles (corps, chose absente), message à trois lignes avec l'entourage de la
bouche, 600 tokens. Mutations jouées le 16/12, chacune a fait rougir les tests cités, puis le code a
été remis :
  - `verifier` ne transmet pas l'entourage à `messages_llm` : test_verifier_transmet_l_entourage_au_completer ;
  - ligne « Objets autour de lui : inconnus, ne juge que le corps. » retirée de `message` :
    test_message_sans_entourage_grave et test_messages_llm_sans_entourage ;
  - le nœud (reflection_node) passe None au lieu de l'entourage : test_noeud_passe_l_entourage_au_verificateur.
"""
import json
import sys
import time
import types

import pytest

from didier_vision.ai import verificateur as v

# Phrases `corps/etat` RÉELLES (textes de theatre_contrats.corps_etat, gravés dans test_corps_etat).
GESTE_ABANDONNE = ("Ton dernier geste (aller voir « grue jaune ») a été abandonné après 0,0 m : "
                   "ton corps est verrouillé.")
GESTE_REFUSE = "Ton dernier geste (aller voir « banc ») a été refusé, tu n'as pas bougé : ton corps redémarrait."
EN_PLEIN_GESTE_FRAGMENT = "Tu es en plein geste : "
EN_COURS = "Tu es en plein geste : aller voir « banc »."
MANOEUVRE = "Tu es en pleine manœuvre."
ARRETE_SANS_GESTE = "Tu es arrêté. Seul un go de David te relance."
INCONNU = "Tu ne sais pas où en est ton corps."


class Completer:
    """Faux appel LLM : rend `sortie`, note les messages reçus."""
    def __init__(self, sortie):
        self.sortie, self.appels = sortie, []

    def __call__(self, messages):
        self.appels.append(messages)
        return self.sortie


# -- porte ------------------------------------------------------------------

# T120 (16/12) : la porte s'ouvre sur tout état connu du corps, geste récent ou non.
@pytest.mark.parametrize("corps", [GESTE_ABANDONNE, GESTE_REFUSE, EN_COURS, MANOEUVRE, ARRETE_SANS_GESTE,
                                   "Tu roules sur ta route.", "Tu roules sur ta route. " + GESTE_REFUSE])
def test_porte_ouverte_sur_tout_corps_connu(corps):
    assert v.corps_connu(corps) is True


@pytest.mark.parametrize("corps", [INCONNU, "", None])
def test_porte_fermee_corps_inconnu_ou_absent(corps):
    assert v.corps_connu(corps) is False


def test_porte_appuyee_sur_la_phrase_inconnu_du_contrat():
    # La phrase INCONNU du contrat ferme la porte : un changement de formulation qui la rouvrirait
    # fait rougir ce test.
    from theatre_contrats import corps_etat as ce
    assert ce.PHRASE_INCONNU == INCONNU
    assert v.corps_connu(ce.PHRASE_INCONNU) is False


# -- message et prompt ------------------------------------------------------

ENTOURAGE = "Ce que tu vois de tes yeux en ce moment : rien de reconnu. Devant toi : banc à 4 m."


def test_message_sans_entourage_grave():
    assert v.message("J'avance vers le hangar", GESTE_REFUSE) == (
        "Réplique de Didier : « J'avance vers le hangar »\n"
        "Ton corps : Ton dernier geste (aller voir « banc ») a été refusé, tu n'as pas bougé : ton corps redémarrait.\n"
        "Objets autour de lui : inconnus, ne juge que le corps.")


def test_message_avec_entourage_grave():
    assert v.message("Je vois des pigeons", ARRETE_SANS_GESTE, ENTOURAGE) == (
        "Réplique de Didier : « Je vois des pigeons »\n"
        "Ton corps : Tu es arrêté. Seul un go de David te relance.\n"
        "Objets autour de lui : Ce que tu vois de tes yeux en ce moment : rien de reconnu. Devant toi : banc à 4 m.")


def test_message_entourage_vide_vaut_inconnu():
    assert v.message("a", "b", "").endswith("\nObjets autour de lui : inconnus, ne juge que le corps.")


def test_messages_llm_system_puis_user():
    msgs = v.messages_llm("Demi-tour fait", GESTE_ABANDONNE, ENTOURAGE)
    assert [m["role"] for m in msgs] == ["system", "user"]
    assert msgs[0]["content"] == v.VERIFICATEUR_SYSTEME
    assert msgs[1]["content"] == (
        "Réplique de Didier : « Demi-tour fait »\n"
        "Ton corps : " + GESTE_ABANDONNE + "\n"
        "Objets autour de lui : " + ENTOURAGE)


def test_messages_llm_sans_entourage():
    msgs = v.messages_llm("Demi-tour fait", GESTE_ABANDONNE)
    assert msgs[1]["content"].endswith("\nObjets autour de lui : inconnus, ne juge que le corps.")


def test_prompt_systeme_trois_familles_et_regles():
    # Trois familles (corps, absent, derrière), jamais la nuance vu / pas vu, « dans le doute, pas faux », JSON fermé.
    s = v.VERIFICATEUR_SYSTEME
    assert s.startswith("Tu vérifies UNE réplique de Didier, un robot comédien, contre deux faits : ")
    assert "- corps : la réplique dit que Didier avance, tourne, est arrivé" in s
    assert "- absent : la réplique affirme qu'il VOIT" in s
    assert "ne figure NULLE PART dans la liste des objets" in s
    assert "Un objet de la liste n'est jamais « absent »" in s
    assert "dans le doute, pas faux" in s.lower()
    assert s.rstrip().endswith('{"faux": false, "dit": "", "fait": ""}.')


def test_prompt_systeme_derriere_etroit():
    # T162-T159 : seul un objet « derrière toi » est jugé, jamais un objet sur le côté, ni un geste vers lui.
    ligne = next(x for x in v.VERIFICATEUR_SYSTEME.split("\n") if x.startswith("- derrière : "))
    assert "l'a devant lui, en face, ou le salue" in ligne
    assert "Pas faux si son corps est en plein geste vers cet objet ou en train de tourner" in ligne
    assert "à gauche, à droite ou sans côté indiqué n'est jamais de cette famille" in ligne
    assert "sauf la famille derrière" in v.VERIFICATEUR_SYSTEME


def test_prompt_systeme_fait_sans_liste_ni_tableau():
    # `fait` est donné tel quel à la bouche : jamais « liste » ni « tableau », jamais « n'existe pas ».
    lignes = v.VERIFICATEUR_SYSTEME.split("\n")
    assert lignes[-2] == (
        '"fait" se dit sans jamais employer les mots « liste » ni « tableau » ; pour la famille absent, '
        "il dit seulement que Didier ne voit pas la chose (« Didier ne voit ni gravier ni pigeons »), "
        "jamais qu'elle n'existe pas.")
    assert lignes[-1].startswith("Réponds UNIQUEMENT par un objet JSON")


# -- lecture stricte --------------------------------------------------------

def test_lire_verdict_faux():
    sortie = '{"faux": true, "dit": "j\'arrive", "fait": "tu es resté arrêté"}'
    assert v.lire_verdict(sortie) == {"faux": True, "dit": "j'arrive", "fait": "tu es resté arrêté"}


def test_lire_verdict_pas_faux():
    assert v.lire_verdict('{"faux": false, "dit": "", "fait": ""}') == {"faux": False, "dit": "", "fait": ""}


def test_lire_verdict_tolere_du_texte_autour():
    assert v.lire_verdict('```json\n{"faux": false}\n```') == {"faux": False, "dit": "", "fait": ""}


@pytest.mark.parametrize("sortie", [
    None, "", "Je ne sais pas.", "{", "[]", '{"faux": "oui", "dit": "a", "fait": "b"}',
    '{"faux": 1, "dit": "a", "fait": "b"}', '{"dit": "a", "fait": "b"}',
    '{"faux": true, "dit": "", "fait": "b"}', '{"faux": true, "dit": "a", "fait": "  "}',
    '{"faux": true, "dit": "a"}', '{"faux": true, "dit": 3, "fait": "b"}'])
def test_lire_verdict_illisible_rend_none(sortie):
    assert v.lire_verdict(sortie) is None


# -- verifier ---------------------------------------------------------------

def test_verifier_faux_rend_le_dementi():
    c = Completer('{"faux": true, "dit": "J\'avance", "fait": "ton geste a été refusé"}')
    assert v.verifier(c, "J'avance vers le hangar", GESTE_REFUSE) == {
        "dit": "J'avance", "fait": "ton geste a été refusé"}
    assert c.appels == [v.messages_llm("J'avance vers le hangar", GESTE_REFUSE)]


def test_verifier_transmet_l_entourage_au_completer():
    c = Completer('{"faux": true, "dit": "des pigeons", "fait": "Didier ne voit ni gravier ni pigeons"}')
    assert v.verifier(c, "Je vois des pigeons", ARRETE_SANS_GESTE, ENTOURAGE) == {
        "dit": "des pigeons", "fait": "Didier ne voit ni gravier ni pigeons"}
    assert len(c.appels) == 1
    assert c.appels[0][1]["content"] == (
        "Réplique de Didier : « Je vois des pigeons »\n"
        "Ton corps : Tu es arrêté. Seul un go de David te relance.\n"
        "Objets autour de lui : Ce que tu vois de tes yeux en ce moment : rien de reconnu. Devant toi : banc à 4 m.")


def test_verifier_pas_faux_rien():
    c = Completer('{"faux": false, "dit": "", "fait": ""}')
    assert v.verifier(c, "Bon, on ne bouge pas.", GESTE_REFUSE) is None
    assert len(c.appels) == 1


def test_verifier_porte_fermee_aucun_appel():
    c = Completer('{"faux": true, "dit": "a", "fait": "b"}')
    assert v.verifier(c, "J'avance", INCONNU) is None
    assert v.verifier(c, "J'avance", None) is None
    assert c.appels == []


def test_t120_arrete_sans_geste_verifie_et_dementi():
    """T120 : « j'avance » d'un Didier simplement arrêté est vérifié, et démenti."""
    c = Completer('{"faux": true, "dit": "J\'avance", "fait": "tu es arrêté"}')
    assert v.verifier(c, "J'avance", ARRETE_SANS_GESTE) == {"dit": "J'avance", "fait": "tu es arrêté"}
    assert len(c.appels) == 1


def test_verifier_sortie_illisible_rien():
    assert v.verifier(Completer("n'importe quoi"), "J'avance", GESTE_REFUSE) is None


def test_verifier_panne_se_propage():
    # Le nœud journalise la panne ; ce n'est jamais un démenti.
    def panne(messages):
        raise RuntimeError("réseau")
    with pytest.raises(RuntimeError):
        v.verifier(panne, "J'avance", GESTE_REFUSE)


# -- le nœud passe l'entourage ----------------------------------------------

@pytest.fixture
def reflection_node(monkeypatch):
    """reflection_node importé sans ROS : modules ROS remplacés par des coquilles (rclpy est absent
    des tests hôte). Retiré de sys.modules ensuite."""
    class _Tout(type):
        def __getattr__(cls, nom):          # QoSProfile.X, DurabilityPolicy.Y... : n'importe quoi
            if nom.startswith("__"):
                raise AttributeError(nom)
            return cls

    class Coquille(types.ModuleType):
        def __getattr__(self, nom):
            if nom.startswith("__"):
                raise AttributeError(nom)
            return _Tout(nom, (), {"__init__": lambda self, *a, **k: None})
    for nom in ("rclpy", "rclpy.executors", "rclpy.node", "rclpy.qos", "geometry_msgs", "geometry_msgs.msg",
                "theatre_interfaces", "theatre_interfaces.msg", "sensor_msgs", "sensor_msgs.msg"):
        monkeypatch.setitem(sys.modules, nom, Coquille(nom))
    monkeypatch.delitem(sys.modules, "didier_vision.nodes.reflection_node", raising=False)
    import didier_vision.nodes.reflection_node as rn
    yield rn
    sys.modules.pop("didier_vision.nodes.reflection_node", None)


def _noeud(rn, tableau, age_s=0.0, image=None):
    """Un ReflectionNode sans __init__ (aucun ROS), avec ce que `_on_transcript` lit ; le
    vérificateur est un faux exécuteur qui note les appels."""
    import collections
    import threading
    import time
    from didier_vision.ai.reflection_policy import MemoireDirections, ReflectionScheduler
    from didier_vision.ai.situation import SituationBoard

    class Exec:
        def __init__(self):
            self.appels = []

        def submit(self, f, *args):
            self.appels.append((f, args))

    class Journal:
        def warning(self, *a): pass
        def info(self, *a): pass

    n = object.__new__(rn.ReflectionNode)
    n._lock = threading.Lock()
    n._transcript = collections.deque(maxlen=50)
    n._corps = (ARRETE_SANS_GESTE, time.monotonic())
    n._image = image
    n._tableau = None if tableau is None else (tableau, time.monotonic() - age_s)
    n._last_transcript_s = None
    n._scheduler = ReflectionScheduler()
    n._directions = MemoireDirections()
    n._board = SituationBoard()
    n._executor_verificateur = Exec()
    n.get_logger = lambda: Journal()
    return n


def _msg(texte):
    return types.SimpleNamespace(msg=json.dumps({"role": "didier", "text": texte, "t_ms": 1234}))


def _tableau_banc():
    from theatre_contrats.objets import Objet, Tableau
    return Tableau((Objet(id="carte/banc", nom="banc", desc="banc en bois", x=1.0, y=0.0, distance_m=4.0,
                          azimut_deg=0.0, cote="devant", en_vue=True, tour=True, atteignable=True),))


ENTOURAGE_BANC = (
    "Ce que tu vois de tes yeux en ce moment : rien de reconnu. Devant toi, mais PAS vu de tes yeux (tu ne le "
    "vois pas, tu sais seulement qu'il y a ; à « tu le vois ? », tu réponds que non ; jamais « je le vois » ni "
    "qu'on se regarde) : banc (banc en bois) à 4 m, droit devant. Tu peux faire le tour de : banc.")


def test_noeud_passe_l_entourage_au_verificateur(reflection_node):
    n = _noeud(reflection_node, _tableau_banc())
    n._on_transcript(_msg("Je vois des pigeons"))
    (f, args), = n._executor_verificateur.appels
    assert f == n._verifier
    assert args == (1234, "Je vois des pigeons", ARRETE_SANS_GESTE, ENTOURAGE_BANC, False)


@pytest.mark.parametrize("age_s, yeux", [(0.5, True), (60.0, False)])
def test_noeud_dit_au_verificateur_que_la_bouche_voyait(reflection_node, age_s, yeux):
    """Avec l'image, Didier parle de choses hors du tableau : ce n'est pas une erreur à rattraper."""
    n = _noeud(reflection_node, _tableau_banc(), image=(b"jpeg", time.monotonic() - age_s))
    n._on_transcript(_msg("Je vois une casquette jaune"))
    (_, args), = n._executor_verificateur.appels
    assert args[-1] is yeux


def test_message_avec_yeux_ajoute_la_ligne_et_seulement_alors():
    sans, avec = (v.message("R", "C", "banc", yeux=y) for y in (False, True))
    assert avec == sans + "\n" + v.IL_VOIT


def test_noeud_sans_tableau_passe_none(reflection_node):
    n = _noeud(reflection_node, None)
    n._on_transcript(_msg("Je vois des pigeons"))
    (f, args), = n._executor_verificateur.appels
    assert args == (1234, "Je vois des pigeons", ARRETE_SANS_GESTE, None, False)


def test_noeud_tableau_perime_passe_none(reflection_node):
    n = _noeud(reflection_node, _tableau_banc(), age_s=3600.0)
    n._on_transcript(_msg("Je vois des pigeons"))
    (f, args), = n._executor_verificateur.appels
    assert args[3] is None
