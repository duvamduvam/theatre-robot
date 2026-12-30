"""Le jeu dans l'appel de réflexion (lot L3, spec I3 R2 quater) : variante « jeu » du prompt, palette, mémoire, lecture
de « jouer » et de son geste composé. Valeurs GRAVÉES en dur : aucune n'est recalculée avec le code testé (les
empreintes ci-dessous sont celles du texte d'AVANT le lot I3-0, calculées à part sur le commit parent)."""
import hashlib
import json

import pytest
from theatre_contrats import impro

from didier_vision.ai import reflection
from didier_vision.ai.reflection import (build_messages, parse_reflection, render_system_prompt)


def sha(texte: str) -> str:
    return hashlib.sha256(texte.encode()).hexdigest()


# -- sans jeu : identique à l'octet ---------------------------------------------------------------

def test_prompt_sans_jeu_identique_a_l_octet():
    """Empreintes du prompt d'avant le lot I3-0 (commit 7b910392) : toute dérive d'un octet rougit. Réempreintes au lot T156 (19/12) : seule
    la règle « Ton corps maintenant » a été ajoutée au prompt système (+227 caractères) ; la section
    du user n'existe que si `corps` est donné, le user de ce test (427 caractères) est inchangé.
    Réempreintes au lot T161 (25/12) : seules les deux phrases sur « s_arreter » (chose proche, jamais loin
    ni derrière) ont changé."""
    assert sha(reflection.REFLECTION_SYSTEM_PROMPT) == (
        "85f6aaff2becd305813879bc9d9320cb19e4be96dccf6ee1280760acada3c99a")
    assert len(reflection.REFLECTION_SYSTEM_PROMPT) == 4802
    rendu = render_system_prompt("David", "le paradis")
    assert sha(rendu) == "9122affe17ef1350337847aabc7895d534db898957aa63a2f01c453783102847"
    assert len(rendu) == 4783
    assert render_system_prompt("David", "le paradis", jeu=False) == rendu


def test_messages_sans_palette_identiques_a_l_octet():
    """Sans `palette`, les messages d'un appel complet (consigne, demande, remarque en marche,
    mémoire, ligne marquée FAUX) sont ceux d'avant le lot."""
    msgs = build_messages(
        [{"role": "david", "text": "Bonjour Didier."},
         {"role": "didier", "text": "Salut.", "faux": "il n'a pas bougé"}],
        "Personne en vue.", "Mission : x.", "Une consigne.", "Une demande.", None,
        partner="David", destination="le paradis", persona="bougon", passing_poi="flaque",
        objets="Objets : banc.", memoire="Ta mémoire x.")
    assert sha(json.dumps(msgs, ensure_ascii=False, sort_keys=True)) == (
        "e100902c1d241d8628e1b443e33fbcc1051661aeb8ad3134257060edd4216dbe")
    assert len(msgs[1]["content"]) == 427


# -- avec jeu ---------------------------------------------------------------------------------------

PALETTE = {"visage": {"joie": "il rit", "gros mot": "il jure"}, "lumieres": {"fete": "arc-en-ciel"},
           "son": {"a/b.wav": "un bip"}}


def test_prompt_jeu_remplace_la_ligne_du_formulaire_une_fois_et_ajoute_le_bloc():
    base = render_system_prompt("David", "le paradis")
    jeu = render_system_prompt("David", "le paradis", jeu=True)
    assert reflection.FORMULAIRE_ACTION in reflection.REFLECTION_SYSTEM_PROMPT   # sinon le replace ne ferait rien
    assert reflection.FORMULAIRE_ACTION not in jeu
    assert jeu.count('"action": "parler" ou "s_arreter" ou "jouer" ou "rien", "geste": {"desc": ') == 1
    assert jeu.startswith(base[:base.index('"action"')]) and jeu.endswith("\n\n" + BLOC_ATTENDU)
    assert "{partner}" not in jeu and "{destination}" not in jeu


# Texte à régler au banc (tools/banc_i3.py) ; gravé : le modifier = rejouer le banc.
BLOC_ATTENDU = """\
Ton corps sait aussi JOUER, et c'est toi qui INVENTES le geste : "action": "jouer" avec "geste". C'est la seule exception à « Tu ne pilotes pas le corps », et elle ne vaut que pour "geste", jamais pour "direction".
- Le geste D'ABORD, la parole ensuite : son corps joue (il peut refuser), puis Didier parle avec ta direction. Ta direction ne nomme ni ne décrit jamais le geste (son corps le lui dira) : elle dit seulement ce que Didier dit ensuite, en mots. "direction": null = un geste muet, il ne dit rien après.
- "temps" : la suite des moments du geste. Chacun a "a", l'instant en secondes depuis le début (10 au plus), et seulement les clés qui changent à cet instant ; le reste continue.
  "tete" : de -100 (tournée à sa gauche) à 100 (à sa droite), 0 = droit devant. "yeux_g", "yeux_d" : pareil, un œil chacun.
  "bras_g", "bras_d" : de -100 (levé vers l'arrière) à 100 (levé vers l'avant), 0 = pendant. Levés tous les deux, ils tiennent ; levé seul, un bras retombe au bout d'une demi-seconde.
  "tourne" : tout son corps pivote sur place, en degrés, + vers sa gauche, - vers sa droite, un tour au plus ; il lui faut 1 s pour se lancer, puis 3 s pour un demi-tour.
  "visage", "lumieres", "son" : un nom exact pris dans « Ce que ton corps peut faire maintenant ».
- « stop » n'existe pas : à la fin, tout revient seul au repos.
- Tout son corps est à toi : vois large et lisible de loin, les bras, le corps qui tourne, le visage et les lumières ensemble, plutôt que le seul cou.
- Un geste répond à ce qui vient d'être dit ou vu, maintenant ; "raison" le dit. Jamais deux fois la même idée (« Joué récemment » dans ta mémoire).
- Jamais sur quelqu'un qui parle : si la dernière ligne de la transcription est une phrase interrompue ou inachevée, c'est "rien". Un échange fragile (un passant timide, hésitant, qui vient d'engager la conversation) ne se bouscule pas par un geste : "rien".
- Le plus souvent : "rien".
Forme de "geste" : {"desc": "<ce que le public voit>", "temps": [{"a": 0, "<clé>": <valeur>, "<clé>": <valeur>}, {"a": <secondes>, "<clé>": <valeur>}]}"""


def test_bloc_jeu_texte_grave():
    assert reflection.BLOC_JEU == BLOC_ATTENDU
    assert reflection.FORMULAIRE_ACTION == '"action": "parler" ou "s_arreter" ou "rien", '
    assert reflection.FORMULAIRE_ACTION_JEU == (
        '"action": "parler" ou "s_arreter" ou "jouer" ou "rien", "geste": {"desc": "<ce que le public voit, 80 '
        'caractères au plus>", "temps": [<1 à 8 temps>]} ou null, ')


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
