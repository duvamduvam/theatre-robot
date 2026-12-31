"""Le jeu dans l'appel de réflexion (lot L3, spec I3 R2 quater) : variante « jeu » du prompt, palette, mémoire, lecture
de « jouer » et de son geste composé. Valeurs GRAVÉES en dur : aucune n'est recalculée avec le code testé."""
import json

import pytest
from theatre_contrats import impro

from didier_vision.ai import reflection
from didier_vision.ai.reflection import (build_messages, parse_reflection, render_system_prompt)


# -- sans jeu : rien du jeu n'est offert -----------------------------------------------------------

def test_prompt_sans_jeu_rien_du_jeu():
    rendu = render_system_prompt("David", "le paradis")
    assert render_system_prompt("David", "le paradis", jeu=False) == rendu
    assert render_system_prompt("David", "le paradis", aller=True) == rendu     # « aller » ne va pas sans « jeu »
    for mot in ('"jouer"', '"geste"', '"aller_voir"', '"cible"', reflection.BLOC_JEU, reflection.BLOC_ALLER):
        assert mot not in rendu


def test_messages_sans_palette():
    """Sans `palette`, un appel complet (consigne, demande, remarque en marche, mémoire, ligne
    marquée FAUX) n'a aucune section de jeu."""
    msgs = build_messages(
        [{"role": "david", "text": "Bonjour Didier."},
         {"role": "didier", "text": "Salut.", "faux": "il n'a pas bougé"}],
        "Personne en vue.", "Mission : x.", "Une consigne.", "Une demande.", None,
        partner="David", destination="le paradis", persona="bougon", passing_poi="flaque",
        objets="Objets : banc.", memoire="Ta mémoire x.")
    assert msgs[0]["content"] == render_system_prompt("David", "le paradis")
    assert msgs[1]["content"] == (
        "Transcription récente :\nDavid : Bonjour Didier.\nDidier : Salut. (FAUX : il n'a pas bougé)\n\n"
        "Perception :\nPersonne en vue.\nObjets : banc.\n"
        "Didier passe devant : flaque — s'il en parle en marchant, une seule phrase courte ; s'il s'arrête, "
        "c'est l'action \"s_arreter\"\n\n"
        "Mission :\nMission : x.\n\nTa mémoire :\nTa mémoire x.\n\n"
        "Consigne du régisseur :\nUne consigne.\n\nDemande de Didier :\nUne demande.\n\n"
        "Personnalité du jour de Didier : bougon")


# -- avec jeu ---------------------------------------------------------------------------------------

PALETTE = {"visage": {"joie": "il rit", "gros mot": "il jure"}, "lumieres": {"fete": "arc-en-ciel"},
           "son": {"a/b.wav": "un bip"}}


def test_prompt_jeu_remplace_la_ligne_du_formulaire_une_fois_et_ajoute_le_bloc():
    base = render_system_prompt("David", "le paradis")
    jeu = render_system_prompt("David", "le paradis", jeu=True)
    assert reflection.FORMULAIRE_ACTION in reflection.REFLECTION_SYSTEM_PROMPT   # sinon le replace ne ferait rien
    assert reflection.FORMULAIRE_ACTION not in jeu
    assert jeu.count('"action": "parler" ou "s_arreter" ou "jouer" ou "rien", "geste": {"desc": ') == 1
    assert jeu.startswith(base[:base.index('"action"')]) and jeu.endswith("\n\n" + reflection.BLOC_JEU)
    assert "{partner}" not in jeu and "{destination}" not in jeu


def test_bloc_jeu_champs_et_bornes():
    # Le texte se règle au banc (tools/banc_i3.py) ; ici, seuls les champs, les bornes et les retenues.
    bloc = reflection.BLOC_JEU
    for champ in ("temps", "a", "tourne", "bras_g", "bras_d", "tete", "yeux_g", "yeux_d", "visage", "lumieres",
                  "son"):
        assert f'"{champ}"' in bloc, champ
    for mot in ('"action": "jouer"', "10 au plus", "360 au plus", "de -100", "à 100", "Jamais un bras levé seul",
                "« Ce que ton corps peut faire maintenant »", "quelqu'un a mal ou de la peine", "inachevée"):
        assert mot in bloc, mot
    assert reflection.FORMULAIRE_ACTION == '"action": "parler" ou "s_arreter" ou "rien", '
    assert reflection.FORMULAIRE_ACTION_JEU == (
        '"action": "parler" ou "s_arreter" ou "jouer" ou "rien", "geste": {"desc": "<ce que le public voit, 80 '
        'caractères au plus>", "temps": [{"a": 0, "<clé>": <valeur>}, <8 au plus>]} ou null, ')


def test_messages_avec_palette_section_sous_la_perception():
    msgs = build_messages([], "Personne en vue.", "Mission : x.", None, None, None,
                          partner="David", destination="le paradis", palette=PALETTE)
    assert msgs[0]["content"] == render_system_prompt("David", "le paradis", jeu=True)
    assert msgs[1]["content"] == (
        "Transcription récente :\n(rien de dit pour l'instant)\n\n"
        "Perception :\nPersonne en vue.\n\n"
        "Ce que ton corps peut faire maintenant :\n"
        '- visage : "joie" (il rit) ; "gros mot" (il jure)\n'
        '- lumieres : "fete" (arc-en-ciel)\n'
        '- son : "a/b.wav" (un bip)\n\n'
        "Mission :\nMission : x.")


def test_sur_sa_route_une_ligne_suit_la_palette():
    user = build_messages([], "Personne en vue.", "Mission : x.", None, None, None, partner="David",
                          destination="le paradis", palette=PALETTE, sur_sa_route=True)[1]["content"]
    assert user == (
        "Transcription récente :\n(rien de dit pour l'instant)\n\n"
        "Perception :\nPersonne en vue.\n\n"
        "Ce que ton corps peut faire maintenant :\n"
        '- visage : "joie" (il rit) ; "gros mot" (il jure)\n'
        '- lumieres : "fete" (arc-en-ciel)\n'
        '- son : "a/b.wav" (un bip)\n'
        'Il est sur sa route : un "tourne" l\'arrête le temps du geste, garde-le pour ce qui le mérite ; '
        'le reste se joue en roulant.\n\n'
        "Mission :\nMission : x.")
    sans = [build_messages([], "x", "y", None, None, None, partner="David", destination="z", sur_sa_route=r)
            for r in (False, True)]
    assert sans[0] == sans[1]                           # jeu pas offert : rien de plus


def test_memoire_du_jeu_texte_grave():
    assert reflection.jeu_memoire(["il salue", "il boude"]) == "Joué récemment : il salue ; il boude."
    assert reflection.jeu_memoire([]) == ""


def test_constantes_gravees():
    assert reflection.ACTION_JOUER == impro.PROPOSITION_JOUER == "jouer"
    assert reflection.ACTIONS == ("parler", "s_arreter", "rien")
    assert reflection.ACTIONS_JEU == ("parler", "s_arreter", "rien", "jouer")
    assert reflection.DIRECTION_JOUE == " (Ton corps vient de jouer : {desc}.)"


# -- lecture de « jouer » ---------------------------------------------------------------------------

def _lire(geste_json, jeu=True, action="jouer"):
    return parse_reflection('{"direction": "Il boude.", "action": "%s", "geste": %s}' % (action, geste_json), jeu)


@pytest.mark.parametrize("geste", [
    {"desc": "il salue", "temps": [{"a": 0, "tete": 40}]},
    {"temps": ["n'importe quoi"], "extra": 3},          # le contenu n'est pas jugé ici : composer, chez le sélecteur
])
def test_jouer_rend_le_geste_tel_quel(geste):
    r = _lire(json.dumps(geste))
    assert (r.action, r.geste, r.geste_rejete, r.direction) == ("jouer", geste, False, "Il boude.")
    assert r.parler is False                            # la parole attend la réponse du corps


@pytest.mark.parametrize("geste", ["null", '"salut"', "[]", "{}", '{"temps": []}', '{"temps": {"a": 0}}',
                                   '{"temps": "0"}', '{"quoi": "coupure"}'])
def test_jouer_sans_geste_lisible_se_lit_rien_et_la_direction_n_est_pas_ouverte(geste):
    r = _lire(geste)
    assert (r.action, r.geste, r.direction, r.geste_rejete, r.parler) == ("rien", None, None, True, False)


def test_jouer_non_offert_est_une_valeur_hors_liste():
    r = _lire('{"temps": [{"a": 0, "tete": 40}]}', jeu=False)
    assert (r.action, r.geste, r.geste_rejete, r.direction) == ("rien", None, False, "Il boude.")


@pytest.mark.parametrize("action", ["parler", "s_arreter", "rien"])
def test_les_autres_actions_ne_portent_pas_de_geste(action):
    r = _lire('{"temps": [{"a": 0, "tete": 40}]}', action=action)
    assert (r.action, r.geste, r.geste_rejete, r.direction) == (action, None, False, "Il boude.")


def test_direction_null_un_geste_muet():
    r = parse_reflection('{"direction": null, "action": "jouer", "geste": {"temps": [{"a": 0}]}}', True)
    assert (r.action, r.direction, r.geste) == ("jouer", None, {"temps": [{"a": 0}]})
