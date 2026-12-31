"""La RÉPONSE DU CORPS à un geste de la bouche, en clair (lot S4-a, 08/12).

Étude docs/etudes/etude-s4-regisseur-bouche.md §4.2 : depuis S4-a, la bouche demande un geste par
un OUTIL, et le résultat de cet outil est une phrase que le LLM lit AVANT d'écrire sa réplique. Ces
phrases vivaient dans la bouche (didier_vision.ai.geste_dabord.REFUS_PHRASES, lot S2b) ; elles
sont ici, un seul endroit, pour que la bouche, le régisseur et les épreuves lisent les mêmes.

Trois moments (§4.2) ; S4-a porte le premier, S4-b la fin du geste :
- tout de suite : PARTI (commencé, PAS fini), FAIT (rien à attendre), REFUSÉ + raison, ou SANS
  RÉPONSE (jamais « accepté » par défaut : sans nouvelle, la bouche doute) ;
- à la fin du geste : arrivé ou abandonné (S4-b : `corps/etat.geste`, lu par la bouche dans
  didier_vision.ai.move_task.MoveTask.on_fin_geste).

Les raisons sont les codes du contrat chat_move (réponse du sélecteur, du régisseur, ou de la garde
de la bouche, source « chat »). Textes GRAVÉS en test (test_reponse_corps.py). Python PUR.
"""
from typing import Optional

from theatre_contrats.chat_move import (CHAT_MOVE_REPLY_DEJA_LA, CHAT_MOVE_REPLY_OBSTACLE, CHAT_MOVE_REPLY_OBSTACLE_M,
                                        CHAT_MOVE_REPLY_PAR_ETAPES)
from theatre_contrats.corps_etat import RAISONS_GESTE, nom_plat, obstacle_dit

# Réponse d'un geste parti : commencé, pas fini (banc S4-0, 08/12 : la forme qui ne fait pas
# raconter le geste comme fait).
PARTI = "Ton corps a commencé. Ce n'est pas fait : tu sauras la suite."
# « Aller voir » un objet connu au-delà de la portée (S4-d suite, 10/12 ; réponse « accepted » +
# chat_move.CHAT_MOVE_REPLY_PAR_ETAPES) : il y va quand même, par étapes — la bouche dit « j'y vais,
# c'est loin », jamais « trop loin ». Pas fini, comme PARTI.
PARTI_LOIN = ("Ton corps est parti : c'est loin, il y va par étapes et s'arrête en route pour voir où il en "
              "est. Ce n'est pas fait : tu sauras la suite.")
# « Arrête-toi » (outil s_arreter) : un stop n'est jamais refusé ni ignoré (contrat chat_move).
ARRETE = "Fait : tu t'arrêtes."
# Le « stop » que David a tapé est parti à sa réception (T231), et un GO a pu suivre : ne rien affirmer.
ARRET_DEJA_PARTI = "Rien à faire de plus : l'arrêt que David a tapé est déjà parti."
# « Regarde » (pause du sélecteur) acceptée : il s'arrête, tourne la TÊTE, et la reprise est la sienne.
# La caméra est sur le BUSTE : tourner la tête ne fait rien voir, la phrase le dit (09/12).
REGARDE = ("Fait : tu t'arrêtes un instant et tu tournes la tête ; ta caméra est sur ton buste, "
           "tu n'en vois pas plus. Ta route reprendra d'elle-même.")
# « Regarde » vers un objet DERRIÈRE lui (lot S4-b, T95) : le sélecteur a demandé un pivot du corps
# (réponse « accepted » qui porte le geste, chat_move.CHAT_MOVE_REPLY_GESTE). Pas fini : la fin du
# pivot arrive à la bouche comme celle de tout geste.
PIVOTE = ("Parti : ton corps pivote pour lui faire face ; ta caméra, sur ton buste, le verra à la fin. "
          "Ce n'est pas fait : tu sauras la suite.")
# « Repars » (go) accepté.
REPART = "Parti : tu reprends ta route."
SANS_REPONSE = "Ton corps n'a pas répondu : tu ne sais pas s'il a bougé."
# Rien n'est parti (lot S4-b, T106) : la bouche n'a PAS publié la demande (arrêt vocal tombé avant,
# ou ceinture « aucun geste en tour spontané »). Rangé dans l'historique à la place de
# SANS_REPONSE, qui y aurait laissé croire qu'un geste avait été demandé au corps ; rien n'est dit.
NON_ENVOYE = "Rien n'est parti : ce geste n'a pas été envoyé à ton corps."
# « Se tourner vers » un objet auquel il fait DÉJÀ face (lot S2c) : un succès sans mouvement.
DEJA_FACE = "deja_face"
DEJA_FACE_PHRASE = "Fait : tu lui fais déjà face : rien n'a bougé, et c'est normal."
# « Aller voir » un objet DÉJÀ À PORTÉE (lot S4-f, T118 ; effet chat_move.CHAT_MOVE_REPLY_DEJA_LA, du
# sélecteur seul) : une arrivée à 0 m — il n'avance pas, il s'arrête là et, si l'objet n'est pas devant,
# se tourne seulement vers lui (`pivot`). Ce n'est pas un trajet (séance du 14/12 : « j'avance vers le
# hangar », puis « tout contre » après 0,24 m).
DEJA_LA_PHRASE = "Tu y es déjà : {objet} est {loin} de toi. Tu n'avances pas, tu t'arrêtes là{tourne}."
DEJA_LA_TOURNE = " et tu te tournes seulement vers lui"
REFUSE = "Refusé : {raison}."
REFUS_INCONNU = "ton corps a refusé, pour une raison que tu ne connais pas"

# Une phrase par raison de refus (codes de chat_move : réponse du jeu, du régisseur, ou de la garde
# de la bouche). Données AU LLM, pas dites telles quelles : il les rejoue en personnage.
REFUS_PHRASES = {
    "arrete": "tu es arrêté par David, et lui seul te relance",
    "arret_de_david": "tu es arrêté par David, et lui seul te relance",
    "corps_sur": "ta sécurité te retient : tu ne peux pas avancer là",
    # T90-a (06/12) : refus d'emblée en zone ARRET, textes de l'étude T90 §7.
    "corps_sur_zone": "quelque chose est trop près devant toi : tu ne peux pas avancer, mais tu peux te tourner",
    "corps_sur_attente": "quelque chose est trop près de toi : tu attends que ça s'écarte",
    "corps_sur_coince": ("tu es coincé : tu ne peux ni avancer, ni tourner, ni reculer ; demande à David "
                         "de te dégager"),
    "hors_seance": "la séance n'est pas lancée : tu ne pars pas de toi-même",
    "sans_superviseur": "personne ne te surveille : tu ne peux pas bouger",
    "pas_ici": "cet objet n'est pas ici",
    "hors_atteinte": "cet objet est trop loin pour un seul geste",
    "unknown": "tu ne connais pas d'objet de ce nom ici",
    "gens_pas_situes": "tu ne sais pas où sont ces gens au juste : trop loin, cachés, ou hors de ta vue. Il faut t'approcher ou te tourner vers eux d'abord",
    "no_position": "tu ne sais pas où il est",
    "no_tour": "il n'y a pas la place d'en faire le tour",
    "no_pose": "tu ne sais pas où tu es",
    CHAT_MOVE_REPLY_OBSTACLE: RAISONS_GESTE[CHAT_MOVE_REPLY_OBSTACLE],   # sans nom lisible (T166)
    "invalid": "la demande est incompréhensible",
    "illisible": "la demande est incompréhensible",
    "recul": "tu ne sais pas reculer",
    # T132 (17/12) : « avancer » refusé, Didier est déjà au bord du couloir du tracé dans ce cap.
    "bord_du_chemin": "tu es au bord du chemin : tu ne vas pas plus loin par là",
    "hors_bornes": "c'est plus que ce que ton corps sait faire en un geste",
    "corps_indisponible": "ton corps redémarre : il ne peut pas bouger pour l'instant",
    # Regard refusé par le sélecteur (lot S4-b, étude S4 §6).
    "sequence": "une séquence de spectacle joue et tient ta tête : tu ne peux pas regarder ailleurs",
    "personne_absente": "tu ne vois personne devant toi",
    # Refus propres à la bouche (lot M4 : une tâche close n'enchaîne plus ; la reprise après un
    # geste est celle du sélecteur, un « repars » de continuation n'en ajoute pas).
    "tache_close": "ta tâche est finie : tu ne fais plus de geste pour elle",
    "reprise_du_corps": "ta route reprendra d'elle-même après ton geste",
}


def raison(reponse) -> str:
    """Réponse de refus (contrat chat_move_reply) -> raison en clair. `reason` d'abord (sous-raison
    du régisseur ou code du sélecteur), puis `effect` (refus du régisseur ou de la garde de la
    bouche : « unknown », « no_tour »…). Inconnue -> REFUS_INCONNU (défaut sûr : un refus)."""
    if reponse.get("effect") == CHAT_MOVE_REPLY_OBSTACLE and isinstance(reponse.get(CHAT_MOVE_REPLY_OBSTACLE), str):
        return obstacle_dit(reponse[CHAT_MOVE_REPLY_OBSTACLE], reponse.get(CHAT_MOVE_REPLY_OBSTACLE_M))
    for cle in (reponse.get("reason"), reponse.get("effect")):
        if isinstance(cle, str) and cle in REFUS_PHRASES:
            return REFUS_PHRASES[cle]
    return REFUS_INCONNU


def deja_la(reponse: dict) -> str:
    """DEJA_LA_PHRASE pour une réponse « deja_la » : l'objet tel que la bouche l'a nommé, la distance
    au bord (`distance_m`), `pivot` ; illisibles -> « cet objet », « tout près », sans pivot."""
    demande = reponse.get("demande")
    objet = demande.get("objet") if isinstance(demande, dict) else None
    d = reponse.get("distance_m")
    if isinstance(d, bool) or not isinstance(d, (int, float)) or not 0 <= d < 1e6:
        loin = "tout près"
    else:
        loin = "à moins d'un mètre" if d < 1.0 else f"à {round(d):d} m"
    return DEJA_LA_PHRASE.format(objet=nom_plat(objet) if isinstance(objet, str) and objet.strip()
                                 else "cet objet", loin=loin,
                                 tourne=DEJA_LA_TOURNE if reponse.get("pivot") is True else "")


def resultat(cmd, reponse) -> str:
    """Résultat de l'outil d'un geste `cmd` (« aller_voir », « pause », « go »…) pour la `reponse`
    du corps (dict du contrat chat_move_reply, ou None si rien n'est venu à temps)."""
    if not isinstance(reponse, dict):
        return SANS_REPONSE
    effet = reponse.get("effect")
    if effet == DEJA_FACE:
        return DEJA_FACE_PHRASE
    if effet == CHAT_MOVE_REPLY_DEJA_LA:
        return deja_la(reponse)
    if effet != "accepted":
        return REFUSE.format(raison=raison(reponse))
    if cmd == "pause":
        return PIVOTE if isinstance(reponse.get("geste"), dict) else REGARDE
    if cmd == "go":
        return REPART
    if reponse.get(CHAT_MOVE_REPLY_PAR_ETAPES) is True:
        return PARTI_LOIN
    return PARTI


def en_reserve(demande, reponse) -> Optional[bool]:
    """Que vaut `reponse` (chat_move_reply) pour un tour qui attend celle de `demande` ? None = pas pour
    lui ; False = finale ; True = provisoire (T164, séance du 25/12 : « je roule déjà », immobile).

    L'« accepted » du JEU à un geste dit seulement « transmis » : le régisseur peut encore refuser dans
    le même dixième de seconde. Tout le reste est final : un refus, le verdict du régisseur, et une
    approche par étapes (le régisseur répond à chaque étape, sous une autre demande). « go », « pause »
    et « stop » se décident au jeu : l'avis du régisseur n'y compte pas."""
    if reponse.get("demande") != demande:
        return None
    if demande.get("cmd") in ("go", "pause", "stop"):
        return None if reponse.get("source") == "director" else False
    return (reponse.get("source") == "jeu" and reponse.get("effect") == "accepted"
            and reponse.get(CHAT_MOVE_REPLY_PAR_ETAPES) is not True)
