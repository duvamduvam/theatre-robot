"""Vérificateur de répliques (lot S4-g g-1, didier_vision.ai.verificateur) : porte, message, lecture
stricte, enchaînement. Aucun réseau : le `completer` est un faux. Valeurs attendues gravées en littéral."""
import json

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

def test_message_grave():
    assert v.message("J'avance vers le hangar", GESTE_REFUSE) == (
        "Réplique de Didier : « J'avance vers le hangar »\n"
        "Ton corps : " + GESTE_REFUSE)


def test_messages_llm_system_puis_user():
    msgs = v.messages_llm("Demi-tour fait", GESTE_ABANDONNE)
    assert [m["role"] for m in msgs] == ["system", "user"]
    assert msgs[0]["content"] == v.VERIFICATEUR_SYSTEME
    assert msgs[1]["content"] == v.message("Demi-tour fait", GESTE_ABANDONNE)


def test_prompt_systeme_garde_ses_trois_regles():
    # Une seule famille (le corps), « dans le doute, pas faux », sortie JSON fermée.
    assert "dans le doute, pas faux" in v.VERIFICATEUR_SYSTEME.lower()
    assert "Tu ne juges RIEN d'autre : pas ce qu'il voit" in v.VERIFICATEUR_SYSTEME
    assert v.VERIFICATEUR_SYSTEME.rstrip().endswith('{"faux": false, "dit": "", "fait": ""}.')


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
