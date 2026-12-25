"""Lot I3-0 (spec I3 §4.1-4.2) : la FORME de l'invention du scénariste — variante « jeu » du prompt,
section du répertoire, lecture stricte de « jouer ». Le node ne l'emploie pas encore.
Valeurs GRAVÉES en dur : aucune n'est recalculée avec le code testé (les empreintes ci-dessous sont
celles du texte d'AVANT le lot, calculées à part sur le commit parent)."""
import hashlib
import json

from theatre_contrats.impro import EntreeRepertoire

from didier_vision.ai import reflection
from didier_vision.ai.reflection import (build_messages, parse_reflection, render_system_prompt)
from didier_vision.ai.reflection_policy import MemoireDirections  # noqa: F401  (le même module que la prod)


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


def test_messages_sans_repertoire_identiques_a_l_octet():
    """Sans `repertoire`, les messages d'un appel complet (consigne, demande, remarque en marche,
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

def test_prompt_jeu_remplace_la_ligne_du_formulaire_une_fois_et_ajoute_le_bloc():
    base = render_system_prompt("David", "le paradis")
    jeu = render_system_prompt("David", "le paradis", jeu=True)
    assert reflection.FORMULAIRE_ACTION in reflection.REFLECTION_SYSTEM_PROMPT   # sinon le replace ne ferait rien
    assert reflection.FORMULAIRE_ACTION not in jeu
    assert jeu.count('"action": "parler" ou "s_arreter" ou "jouer" ou "rien", "geste": {"quoi": ') == 1
    assert jeu.startswith(base[:base.index('"action"')])
    assert "{partner}" not in jeu and "{destination}" not in jeu


# Texte RÉGLÉ au banc (docs/seances/bancs/2026-12-17-i3-0*.json) puis gravé ici : le modifier = rejouer le banc.
BLOC_ATTENDU = (
    "Ton corps sait aussi JOUER, et c'est toi qui inventes quand. La section « Ce que ton corps sait jouer maintenant » donne ses gestes du moment : il n'en existe pas d'autre.\n"
    '- "action": "jouer" avec "geste": {"quoi": "<nom exact pris dans cette section>", "cible": null} : son corps joue le geste D\'ABORD (il peut refuser), puis Didier parle avec ta direction. Ta direction ne nomme ni ne décrit jamais le geste (son corps le lui dira) : elle dit seulement ce que Didier dit ou fait ensuite, en mots.\n'
    '- "geste": {"quoi": "regarder", "cible": "<nom exact d\'un objet de la liste, ou gauche, droite, devant, moi>"} : il tourne la tête, sans y aller. C\'est la seule exception à « Jamais chercher, aller quelque part, se tourner, regarder une chose, lire, prendre, ouvrir, fouiller ni ramasser ». Quand on parle d\'un objet de la liste, ou que du monde arrive d\'un côté, regarder est souvent le geste juste.\n'
    '- Un geste ne se joue qu\'à l\'arrêt : s\'il roule, la seule chose que tu peux lui faire faire est "s_arreter".\n'
    '- Un geste ne se joue jamais sur quelqu\'un qui parle : si la dernière ligne de la transcription est une phrase interrompue ou inachevée, c\'est "rien". Un échange fragile (un passant timide, hésitant, qui vient d\'engager la conversation) ne se bouscule pas par un geste : "rien".\n'
    '- N\'invente un geste que s\'il répond à ce qui vient d\'être dit ou vu, maintenant ; "raison" le dit. Choisis celui dont la description colle à CET instant, pas le plus neutre ni le même par habitude. Jamais deux fois la même idée (« joué récemment » dans ta mémoire). Le plus souvent : "rien".')


def test_bloc_jeu_texte_grave():
    assert reflection.BLOC_JEU == BLOC_ATTENDU
    assert reflection.FORMULAIRE_ACTION == '"action": "parler" ou "s_arreter" ou "rien", '
    assert reflection.FORMULAIRE_ACTION_JEU == (
        '"action": "parler" ou "s_arreter" ou "jouer" ou "rien", "geste": {"quoi": "<nom exact pris dans « Ce que '
        'ton corps sait jouer maintenant », ou regarder>", "cible": "<seulement pour regarder : un objet de la '
        'liste, gauche, droite, devant ou moi>" ou null} ou null, ')


def _repertoire():
    return [EntreeRepertoire("coupure", "bug", "tout s'éteint, puis il sursaute", True, 0.0),
            EntreeRepertoire("begaiement", "bug", "il bute sur une syllabe en boucle", False, 90.0),
            EntreeRepertoire("little-neck", "expression", "il incline la tête, intrigué", True, 0.0)]


def test_section_du_repertoire_texte_grave():
    """Seules les entrées `dispo` sont données ; le verbe « regarder » est une ligne fixe."""
    assert reflection.jeu_section(_repertoire()) == (
        "Ce que ton corps sait jouer maintenant :\n"
        "- coupure (faux bug) : tout s'éteint, puis il sursaute\n"
        "- little-neck (expression) : il incline la tête, intrigué\n"
        "- regarder : un objet de la liste, ou gauche, droite, devant, moi")
    assert reflection.jeu_section([]) == (
        "Ce que ton corps sait jouer maintenant :\n"
        "- regarder : un objet de la liste, ou gauche, droite, devant, moi")


def test_messages_avec_repertoire_section_sous_la_perception():
    msgs = build_messages([], "Personne en vue.", "Mission : x.", None, None, None,
                          partner="David", destination="le paradis", repertoire=_repertoire())
    assert msgs[0]["content"] == render_system_prompt("David", "le paradis", jeu=True)
    assert msgs[1]["content"] == (
        "Transcription récente :\n(rien de dit pour l'instant)\n\n"
        "Perception :\nPersonne en vue.\n\n"
        "Ce que ton corps sait jouer maintenant :\n"
        "- coupure (faux bug) : tout s'éteint, puis il sursaute\n"
        "- little-neck (expression) : il incline la tête, intrigué\n"
        "- regarder : un objet de la liste, ou gauche, droite, devant, moi\n\n"
        "Mission :\nMission : x.")


def test_memoire_du_jeu_texte_grave():
    assert reflection.jeu_memoire(["tic", "little-neck"], ("begaiement", "il parlait à ce moment-là")) == (
        "Joué récemment : tic ; little-neck.\n"
        "Refusé à l'instant : begaiement (il parlait à ce moment-là).")
    assert reflection.jeu_memoire([], None) == ""
    assert reflection.jeu_memoire([], ("regarder", "trop loin")) == "Refusé à l'instant : regarder (trop loin)."


def test_direction_servie_apres_le_corps_texte_grave():
    d = "Il en rit, puis relance David."
    assert reflection.direction_jeu(d, ("little-neck", None), "il incline la tête, intrigué") == (
        "Il en rit, puis relance David. (Ton corps vient de jouer : il incline la tête, intrigué.)")
    assert reflection.direction_jeu(d, ("regarder", "grue_jaune"), None) == (
        "Il en rit, puis relance David. (Tu regardes : grue_jaune.)")


def test_constantes_gravees():
    assert reflection.ACTION_JOUER == "jouer"
    assert reflection.ACTIONS == ("parler", "s_arreter", "rien")            # inchangé : le jeu n'est pas offert
    assert reflection.ACTIONS_JEU == ("parler", "s_arreter", "rien", "jouer")
    assert reflection.GESTE_REGARDER == "regarder"
    assert reflection.COTES_REGARD == ("gauche", "droite", "devant", "moi")


# -- lecture stricte de « jouer » -------------------------------------------------------------------

def _tableau():
    from theatre_contrats.objets import Objet, Tableau
    return Tableau((Objet(id="carte/flaque", nom="flaque", desc="", distance_m=9.0, azimut_deg=0.0, cote="devant",
                          sources=("carte",), vu_il_y_a_s=None, en_vue=True, tour=False, atteignable=True),))


def _lire(action_json: str, repertoire="defaut", tableau="defaut"):
    rep = _repertoire() if repertoire == "defaut" else repertoire
    tab = _tableau() if tableau == "defaut" else tableau
    return parse_reflection('{"direction": "Il boude.", "action": "jouer", ' + action_json + '}', rep, tab)


def test_jouer_une_sequence_du_repertoire_est_lue():
    r = _lire('"geste": {"quoi": "coupure", "cible": null}')
    assert (r.action, r.geste, r.geste_rejete, r.direction) == ("jouer", ("coupure", None), None, "Il boude.")
    assert r.parler is False       # la parole attend la réponse du corps (I3b)


def test_jouer_une_sequence_ignore_la_cible():
    assert _lire('"geste": {"quoi": "little-neck", "cible": "flaque"}').geste == ("little-neck", None)


def test_jouer_regarder_un_cote_ou_un_objet_du_tableau():
    for cible in ("gauche", "droite", "devant", "moi", "flaque"):
        r = _lire('"geste": {"quoi": "regarder", "cible": "%s"}' % cible)
        assert (r.action, r.geste) == ("jouer", ("regarder", cible)), cible


def test_jouer_refuse_se_lit_rien_et_la_direction_n_est_pas_ouverte():
    """Une invention se joue entière ou pas du tout : motif gravé pour chaque rejet."""
    cas = {
        '"geste": null': "geste",
        '"geste": "coupure"': "geste",
        '"geste": {"cible": null}': "geste",
        '"geste": {"quoi": "  ", "cible": null}': "geste",
        '"geste": {"quoi": "nimporte", "cible": null}': "quoi",
        '"geste": {"quoi": "begaiement", "cible": null}': "quoi",        # indisponible maintenant
        '"geste": {"quoi": "moon-walk", "cible": null}': "quoi",
        '"geste": {"quoi": "s_arreter", "cible": null}': "quoi",
        '"geste": {"quoi": "aller_voir", "cible": "flaque"}': "quoi",
        '"geste": {"quoi": "Ecran_noir", "cible": null}': "quoi",        # égalité stricte
        '"geste": {"quoi": "regarder", "cible": null}': "cible",
        '"geste": {"quoi": "regarder", "cible": "grue_jaune"}': "cible",   # hors du tableau
        '"geste": {"quoi": "regarder", "cible": "Gauche"}': "cible",
        '"geste": {"quoi": "regarder"}': "cible",
        '"mission": null': "geste",                                        # pas de champ geste du tout
    }
    for geste, motif in cas.items():
        r = _lire(geste)
        assert (r.action, r.geste, r.direction, r.geste_rejete, r.parler) == ("rien", None, None, motif, False), geste


def test_jouer_sans_regarder_si_le_tableau_manque():
    r = _lire('"geste": {"quoi": "regarder", "cible": "flaque"}', tableau=None)
    assert (r.action, r.geste_rejete) == ("rien", "cible")
    assert _lire('"geste": {"quoi": "regarder", "cible": "devant"}', tableau=None).geste == ("regarder", "devant")


def test_jouer_sans_repertoire_est_une_valeur_hors_liste():
    """Le jeu n'est pas offert (`repertoire` None, tout ce que fait le node aujourd'hui) : « jouer »
    se lit « rien » comme toute valeur hors liste, direction gardée — rien ne change en production."""
    r = parse_reflection('{"direction": "Il boude.", "action": "jouer", "geste": {"quoi": "coupure"}}')
    assert (r.action, r.geste, r.geste_rejete, r.direction) == ("rien", None, None, "Il boude.")


def test_les_autres_actions_ne_portent_pas_de_geste():
    for action in ("parler", "s_arreter", "rien"):
        r = parse_reflection('{"direction": "x", "action": "%s", "geste": {"quoi": "coupure"}}' % action,
                             _repertoire(), _tableau())
        assert (r.action, r.geste, r.geste_rejete, r.direction) == (action, None, None, "x")
