"""La forme des demandes de `rehearsal/chat_move` et de leurs réponses (`rehearsal/chat_move_reply`)
— lot L5-2b (D4), ex-didier_rehearsal.contracts : le régisseur, le sélecteur de jeu et son relais
dégradé les lisent ici, sans importer le régisseur. Noms des topics : topics.REHEARSAL_CHAT_MOVE,
topics.REHEARSAL_CHAT_MOVE_REPLY (et topics.JEU_CHAT_MOVE, même payload, sélecteur -> régisseur, plus
l'heure où David a dit son ordre : CHAT_MOVE_DIT_A).
Noms des constantes repris à l'identique (préfixe CHAT_MOVE_ compris) : le déménagement ne change
que la ligne d'import. Python PUR, stdlib seulement.
"""
import math
from typing import NamedTuple, Optional

# Mouvement à la voix (lot I1, 22/10) : ordre de marche demandé par Didier,
# StringTime, payload JSON "go" | "stop". PRODUCTEUR : chat_node (dépôt
# vision, seulement si CHAT_MOUVEMENT est posé — banc de répétition) ;
# CONSOMMATEUR : le régisseur SEUL (par le sélecteur, sauf le « stop » de David lu
# aussi en direct, T190), qui décide et agit par route /
# route_speed (jamais au-dessus de la vitesse en vigueur, jamais contre un
# `off` de David). Sur le vrai robot il n'y a pas de régisseur : sans effet.
# Chaîne gravée des deux côtés (CHAT_MOVE_TOPIC de chat_node).
# ORIGINE (lot S1, 25/11, docs/spec-S1-ordres-propositions.md §1) : chaque demande dit qui la
# porte. Marche : {"cmd": "stop"|"go"|"pause", "origine": "david"|"didier"} ; les gestes
# (aller_voir, tourner, avancer, tour_de) gagnent le même champ. « david » = un ORDRE (mot
# d'arrêt, console, geste né d'un tour humain) ; « didier » = une PROPOSITION (le « marche:
# stop » interprété par le LLM ou la continuation d'une tâche, les reprises et lubies du
# sélecteur). Seul un ordre pose ou lève le verrou du sélecteur. Le régisseur n'ignore JAMAIS un
# « stop » ; il retient l'origine de l'arrêt vocal en cours : un « go » « didier » ne lève qu'un
# arrêt « didier », un « go » « david » lève tout ; hors séance, il refuse seulement les GESTES
# « didier » (règle R1 du 25/11, après la relecture adverse du lot S1).
# Les anciennes formes (chaîne "stop"/"go"/"pause", objet sans `origine`) restent acceptées
# et sont lues « david » (sens sûr pour un stop : il verrouille) — cf. lire_chat_move.
# Topic : topics.REHEARSAL_CHAT_MOVE.
CHAT_MOVE_ORIGINE_DAVID = "david"
CHAT_MOVE_ORIGINE_DIDIER = "didier"
CHAT_MOVE_ORIGINES = (CHAT_MOVE_ORIGINE_DAVID, CHAT_MOVE_ORIGINE_DIDIER)
# Ordres de marche (valeur de `cmd`, ou ancienne forme chaîne).
CHAT_MOVE_STOP = "stop"
CHAT_MOVE_GO = "go"
# Lot M1 (spec-aller-voir.md §2.2) : même topic, payload JSON OBJET
# {"cmd": "aller_voir", "objet": "<texte>"} en plus de "go"/"stop". Chaîne
# gravée des deux côtés.
CHAT_MOVE_GOTO_CMD = "aller_voir"
# Lot M2 (spec-aller-voir.md §7.2-§7.3) : gestes GÉNÉRAUX CHIFFRÉS (décision
# de David du 31/10 : composables plus tard par un planificateur, pas de cas
# figés). {"cmd": "tourner", "angle_deg": <signé, + = gauche>} (compat
# {"sens": clé de didier_rehearsal.contracts.TURN_DEG_COMPAT}) ; {"cmd": "avancer", "metres": <m>}.
# Chaînes gravées des deux côtés.
CHAT_MOVE_TURN_CMD = "tourner"
CHAT_MOVE_FORWARD_CMD = "avancer"
# Lot M3 (spec-aller-voir.md §8.2) : « faire le tour de X » en UN geste
# (David, 01/11 : pivot + 1 m + relance à chaque réplique, « super
# laborieux »). {"cmd": "tour_de", "objet": "<texte>", "sens": "gauche"|
# "droite"} (sens absent = "gauche"). Chaîne gravée des deux côtés.
CHAT_MOVE_TOUR_CMD = "tour_de"
# Lot S2c (spec-S2-le-corps-raconte.md §5, 28/11) : « se tourner vers un objet NOMMÉ ».
# {"cmd": "tourner_vers", "objet": "<texte>", "id": "<id du tableau>"} — la régie calcule
# l'angle depuis SA pose (x, y, cap) et la position de l'objet, puis exécute le pivot par le
# chemin EXISTANT de « tourner » (mêmes bornes TURN_MAX_DEG, même corps sûr, même route_goto).
# Pourquoi : séances des 25 et 26/11 — « regarde l'éléphant à droite » donnait un pivot DEVINÉ
# de -90° (le LLM invente un angle). Le LLM ne devine plus d'angle pour un objet qu'il nomme.
# Chaîne gravée des deux côtés.
CHAT_MOVE_TURN_TO_CMD = "tourner_vers"
# HALTE (bugs joués B5b, 26/12, étude bugs §11.3) : Didier quitte sa route avant un bug joué.
# {"cmd": "halte", "origine": "didier"}, du SÉLECTEUR au régisseur seulement : la bouche et la page ne peuvent
# pas la demander (absente de repertoire.COMMANDES_REGISSEUR et de console.CMDS). Une manœuvre vide : zéro
# franc, puis `arrived`, sans regarder la pose. Pas un « stop » : sous un stop la route reste « on » et
# publie un zéro continu au-dessus des roues du bug. Ce texte est aussi le NOM de la manœuvre (route_goto_result).
CHAT_MOVE_HALTE_CMD = "halte"
# CURSEUR (bugs joués B5b, 26/12) : David a bougé le curseur de vitesse. Pas une demande : le RÉGISSEUR, seul à
# distinguer ce geste de ses propres vitesses, l'annonce au sélecteur sur rehearsal/chat_move_reply (`demande` =
# {"cmd": "curseur", "origine": "david"}, effect « accepted ») ; c'est un ordre de David, qui coupe un bug joué.
# Le champ `valeur` porte la position (0 à 1) : à 0, Didier ne tourne pas, donc aucun bug (R10).
CHAT_MOVE_CURSEUR_CMD = "curseur"
CHAT_MOVE_REPLY_VALEUR = "valeur"
# Lot « texte raccord » (18/11, séance de 21:35, « il y a une lettre sur le banc, tu pourrais
# regarder ») : payload JSON "pause" = « regarde ça » — s'arrêter, regarder (le sélecteur publie
# lui-même un `look` devant, dans le même tick — fumée du 28/11 ; la bouche peut en ajouter un),
# puis reprendre la route. Consommateur : le sélecteur de jeu, qui
# relaie « stop » sans verrou puis « go » après un silence tiré dans [reprise.min_s, reprise.max_s]
# (lot S1, 25/11 : une seule reprise) ; le relais dégradé et le régisseur (s'il en reçoit une) la
# prennent pour un « stop » (sens sûr, sans reprise). Chaîne gravée des deux côtés
# (conversation.PAUSE_CMD de chat_node).
CHAT_MOVE_PAUSE = "pause"
# Champ OPTIONNEL de la pause (lot « réglages de parole », 28/11, fumée conversation scène D :
# « il y a une lettre sur le banc » regardait DEVANT, le banc n'était nommé nulle part) :
# {"cmd": "pause", "origine": …, "objet": "<nom dit par la bouche>"}. Le sélecteur le résout
# dans le tableau des objets (theatre_contrats.objets.resoudre, la règle unique) et regarde son
# azimut ; objet absent, inconnu ou sans azimut : il regarde devant, comme avant. Le régisseur
# seul et le relais dégradé l'ignorent (la pause y reste un stop). Chaîne gravée des deux côtés
# (conversation.PAUSE_OBJET de chat_node).
CHAT_MOVE_PAUSE_OBJET = "objet"
# Second champ OPTIONNEL de la pause (lot S4-b, 09/12, étude S4 §6 : le regard n'a plus qu'un
# auteur, le sélecteur) : {"cmd": "pause", "origine": …, "cote": "gauche"|"droite"|"devant"|
# "personne"}. Avant S4-b, la bouche publiait elle-même le `look` d'un côté et le sélecteur
# répondait à la pause sans objet par son regard « devant », qui pouvait l'écraser (T100).
# « personne » = la personne que Didier voit (« regarde-moi »), sinon le partenaire du tableau
# quand sa position est connue (sim, T131 : regardé comme un objet, pivot compris) ; refusée
# « personne_absente » sinon. Chaîne gravée des deux côtés (outils.PAUSE_COTE de la bouche).
CHAT_MOVE_PAUSE_COTE = "cote"
CHAT_MOVE_PAUSE_COTES = ("gauche", "droite", "devant", "personne")
CHAT_MOVE_MARCHE = (CHAT_MOVE_STOP, CHAT_MOVE_GO, CHAT_MOVE_PAUSE)

# RÉPONSE à un geste demandé (15/11, défaut vu en séance : « fais le tour de
# l'éléphant » refusé sans tour, Didier affirmait l'avoir fait) : StringTime
# JSON {"demande": <le dict de chat_move tel que reçu>, "effect": …,
# "reason": <sous-raison | null>, "name": <nom de l'ordre accepté | null>,
# "source": "director" | "jeu"}, VOLATILE. `name` (régisseur, accepted) = le
# `name` que route_goto_result renverra : seule l'issue de CET ordre finit la
# demande (séance du 15/11 21:21 : l'arrivée d'un ancien « aller voir
# elephant » était prise pour la fin du « tour de elephant »).
#  - source "director" : UNE réponse par geste arbitré (aller_voir, tour_de,
#    tourner, avancer ; jamais go/stop), effect = celui du journal
#    (accepted | unknown | no_position | no_tour | invalid | route_off_by_david |
#    no_pose | too_far | hors_seance — lot S1 : geste d'origine « didier » hors séance —
#    | corps_indisponible — 28/11 : route_driver tué par une panne, pas encore rené
#    — S4-f : un aller_voir marqué CHAT_MOVE_DEJA_LA est « accepted », arrivée à 0 m),
#    reason = sous-raison d'invalid (illisible, hors_bornes, recul, sens, bord_du_chemin) ;
#  - source "jeu" (sélecteur didier_jeu) : la demande de la bouche
#    n'a PAS été transmise (effect "dropped", reason = CHAT_MOVE_REPLY_JEU_REASONS)
#    ou le régisseur s'est tu (effect "no_reply"). Lot S2a (27/11, spec-S2 §3) : le
#    sélecteur répond à TOUTE demande d'origine « david » — go, stop, pause et gestes —
#    « accepted » (relayée ; pour un geste : transmise au régisseur, qui rend ensuite
#    SON verdict) ou « dropped » + raison ; un refus « arrete » porte "verrou" (genre du
#    verrou de David : CHAT_MOVE_REPLY_VERROUS). Un stop n'est jamais refusé, et sa
#    réponse part APRÈS lui ; celle d'un geste accepté part AVANT sa transmission (elle
#    précède donc toujours le verdict du régisseur). Demande d'origine « didier » : pas
#    de réponse (sauf « pas_retenu » d'un geste, inchangé).
# Consommateurs : chat_node (didier_vision.ai.move_task : un refus devient une
# fin de geste ÉCHOUÉE, dite en personnage) et le sélecteur (fin d'engagement).
# Le chat apparie par ÉGALITÉ de `demande` avec le geste qu'il a émis (le
# sélecteur relaie la demande de la bouche telle quelle). Nom gravé des deux
# côtés (CHAT_MOVE_REPLY_TOPIC de chat_node).
# Topic : topics.REHEARSAL_CHAT_MOVE_REPLY.
CHAT_MOVE_REPLY_ACCEPTED = "accepted"
CHAT_MOVE_REPLY_DROPPED = "dropped"
CHAT_MOVE_REPLY_NO_REPLY = "no_reply"
# Refus du RÉGISSEUR (28/11) : geste reçu entre le kill de route_driver et sa renaissance (cause
# « boot ») — l'ordre partirait dans le vide. Code gravé des deux côtés (move_task, reponse_corps).
CHAT_MOVE_REPLY_CORPS_INDISPONIBLE = "corps_indisponible"
# Refus d'une halte (CHAT_MOVE_HALTE_CMD) par le régisseur, `reason` = une des raisons : la route ne roule pas,
# un arrêt est tenu (arrêt posé, vitesse à 0), David l'a coupée, une manœuvre est ordonnée, ou la
# demande ne vient pas de Didier.
CHAT_MOVE_REPLY_HALTE_REFUSEE = "halte_refusee"
CHAT_MOVE_REPLY_HALTE_RAISONS = ("origine", "route_off_par_david", "arret_pose", "pas_en_route", "manoeuvre")
# « Aller voir » DÉJÀ À PORTÉE (lot S4-f, 14/12, T118 ; séance du 14/12 : « j'avance vers le hangar »
# puis « je suis tout contre » après 0,24 m ; relecture adverse C2 et décision du 14/12) : UN SEUL
# endroit en décide, le SÉLECTEUR, sur le tableau (objets.deja_la). Il répond alors à la bouche
# CHAT_MOVE_REPLY_DEJA_LA au lieu de « accepted » — avec "distance_m" (m, au cm : distance au bord) et
# "pivot" (bool : il se tourne seulement vers lui) — et transmet QUAND MÊME la demande au régisseur,
# marquée CHAT_MOVE_DEJA_LA = "pivot" | "devant" : le régisseur en fait une ARRIVÉE à 0 m (la route
# qui roulait s'arrête, pivot face au bord si "pivot", issue « arrived », reprise comme après toute
# arrivée). Jamais un trajet, jamais « tu n'as pas bougé » pendant qu'il roule.
# Codes gravés des deux côtés (reponse_corps, corps_etat, move_task, sélecteur, régisseur).
CHAT_MOVE_REPLY_DEJA_LA = "deja_la"
CHAT_MOVE_DEJA_LA = "deja_la"
CHAT_MOVE_DEJA_LA_MODES = ("pivot", "devant")
# Raisons d'un « dropped » du sélecteur (codes gravés des deux côtés : le chat
# les traduit en clair, didier_vision.ai.move_task.REFUSAL_REASONS).
# « pas_ici » / « hors_atteinte » (lot O1, 18/11 ; remplacent « trop_loin » du 15/11) :
# aller_voir / tour_de de la bouche vers un objet du tableau des objets qui n'est pas
# `atteignable` — connu mais ni en vue ni à portée (pas_ici), ou en vue mais trop loin ou
# trop incertain (hors_atteinte) ; la réponse porte alors "distance_m" (m, 0,1) et "cote"
# (devant | gauche | droite | derriere) pour que Didier dise où il est. Le chat produit les
# MÊMES codes quand sa propre garde refuse (source "chat").
# Lot S1 (25/11) : un ORDRE de David n'est plus refusé que pour « arrete » (verrou de David),
# « sans_superviseur », « pas_ici » / « hors_atteinte » (impossible) — « fatigue », « trop_tot »
# et « ignore » ne servaient qu'à pondérer une demande de la bouche : retirés. « pas_retenu » ne
# sert plus qu'à une PROPOSITION de geste (origine « didier »), qu'aucun producteur n'émet en S1.
# Les refus « qui donnent du jeu » (étude assainissement §8.1, réponse 2) reviendront avec le
# régisseur LLM (lot S4), seul à pouvoir les dire.
# Lot S2a (27/11) : « corps_sur » — le corps sûr est VERROUILLÉ (ou pas encore armé, état
# DEMARRAGE) : un go ou un geste de David n'est ni relayé ni transmis (rien ne bougerait, et un
# go relayé lèverait l'arrêt de David pour un départ surprise au réarmement). Pas pour une zone
# ARRET : le corps sûr y filtre chaque consigne, un pivot pour se dégager doit rester possible.
# « hors_seance » reste un code du RÉGISSEUR (geste « didier ») : le sélecteur ne refuse jamais
# un ordre de David hors séance (spec-S1 R1, R5 : il part).
# T90-a (06/12, étude T90 §7) : en zone ARRET, un geste que le corps sûr couperait est refusé
# D'EMBLÉE, code = la cause de corps/etat : « corps_sur_zone » (avancer, le pivot reste permis),
# « corps_sur_attente » / « corps_sur_coince » (aucun pivot possible). Le pivot, lui, part.
# Lot S4-b (09/12, étude S4 §6) : refus d'un REGARD (pause) par le sélecteur — « sequence » (une
# séquence de spectacle que Didier n'a pas lancée a la main sur la tête), « personne_absente »
# (« regarde-moi », personne en vue).
CHAT_MOVE_REPLY_JEU_REASONS = ("arrete", "sans_superviseur", "pas_retenu", "degrade", "pas_ici",
                               "hors_atteinte", "corps_sur", "corps_sur_zone", "corps_sur_attente",
                               "corps_sur_coince", "sequence", "personne_absente")
# Lot S4-b (T95, étude S4 §6) : une pause vers un objet HORS du débattement du cou (derrière lui)
# devient un pivot du corps vers lui. La réponse « accepted » du sélecteur porte alors ce geste
# sous "geste" (le `tourner_vers` tel qu'il part au régisseur) : la bouche suit sa fin comme celle
# de tout geste (MoveTask), et ne dit pas « je regarde » d'un pivot pas fini.
CHAT_MOVE_REPLY_GESTE = "geste"
# APPROCHE PAR ÉTAPES (S4-d suite, 10/12 ; objets.ETAPE_MAX_M) : un « aller voir » de David vers un
# objet connu AU-DELÀ de la portée (objet `par_etapes` du tableau) n'est plus refusé ; la réponse
# « accepted » du sélecteur porte alors "par_etapes": true (et "distance_m") — la bouche dit « j'y
# vais, c'est loin » (reponse_corps.PARTI_LOIN), jamais « trop loin ». Le sélecteur envoie ensuite au
# régisseur des « aller voir » marqués "etape" (CHAT_MOVE_ETAPE, rang 1, 2…), qui répond « accepted »
# avec "derniere" (CHAT_MOVE_REPLY_DERNIERE : cette étape finit devant l'objet). La bouche ne voit
# que SA demande : la fin de la suite lui arrive par corps/etat.geste (arrivé ou abandonné).
CHAT_MOVE_REPLY_PAR_ETAPES = "par_etapes"
CHAT_MOVE_ETAPE = "etape"
CHAT_MOVE_REPLY_DERNIERE = "derniere"
# OBJET EN TRAVERS (T166, 25/12) : un « aller voir » (ou une étape) dont la ligne droite passe sur un autre objet
# connu est refusé par le régisseur ; `effect` vaut "obstacle", et le nom de l'objet est sous la même clé.
CHAT_MOVE_REPLY_OBSTACLE = "obstacle"
# T199 (26/12) : à combien de mètres de Didier, le long de cette ligne. Le trajet est jugé jusqu'au bout : l'objet
# peut être loin et caché, et la bouche le disait alors devant lui.
CHAT_MOVE_REPLY_OBSTACLE_M = "obstacle_m"
# AU BORD DU CHEMIN (lot S4-f, relecture adverse B1, 14/12) : le point d'arrêt d'un « aller voir » reste
# dans le couloir du tracé (didier_rehearsal.decisions_gestes.COULOIR_M) ; s'il en sortait, Didier
# s'arrête au dernier point du couloir. La réponse « accepted » du régisseur porte alors
# "bord_du_chemin" = sa distance à l'objet à l'arrêt (m, 0,1) : la fin du geste le dit (« tu t'es arrêté
# au bord du chemin, il est encore à X m »), jamais « tu es arrivé ».
# « Avancer » aussi (T132, 17/12) : une ligne droite qui sortirait du couloir est raccourcie à son
# dernier point ; "accepted" porte alors "bord_du_chemin" = les mètres NON faits (« il te manquait X m »)
# et `name` celui de l'ordre raccourci. Moins de 0,1 m permis : refus invalid / "bord_du_chemin".
CHAT_MOVE_REPLY_BORD_DU_CHEMIN = "bord_du_chemin"
# NUMÉRO de demande (lot S4-b, T105) : champ OPTIONNEL "n" (entier) de toute demande de la bouche.
# Les réponses (chat_move_reply), l'issue du geste dans corps/etat et les ré-émissions du sélecteur
# répètent la demande TELLE QUELLE, numéro compris : deux demandes identiques successives (deux
# « avance d'un mètre ») ne se confondent plus à l'appariement par égalité. Les consommateurs
# l'ignorent (régisseur, relais dégradé). Chaîne gravée des deux côtés (outils.NUMERO de la bouche).
# T108 (S4-c) : un entier qui ne se répète pas d'un démarrage de la bouche à l'autre (il part de
# l'horloge en ms) : corps/etat garde le dernier geste 60 s, un « n » neuf ne doit jamais le rejoindre.
CHAT_MOVE_NUMERO = "n"
# HEURE DITE (T207, 27/12) : {"cmd": "go", "origine": "david", "dit_a": <secondes époque>}, sur jeu/chat_move seulement ;
# de même sur un geste. Les ordres de David font un détour par le sélecteur, son « stop » arrive aussi en direct (T190) :
# sans l'heure où il l'a dit, un ordre lent défait un stop plus récent. Posée par le sélecteur (ou son relais dégradé) sur
# tout ce qu'il envoie au nom de David sauf un stop (étape, « reviens » compris), retirée par le régisseur = la plus
# ancienne de l'émission (bouche, console) et de l'ARRIVÉE au sélecteur, qui est sur la machine du régisseur : une page
# en avance ne rajeunit pas un vieil ordre. Le régisseur compare à l'arrivée du stop chez lui, même machine encore.
# Absente ou illisible : l'ordre passe comme sans elle.
# Sur un « stop » de la bouche relayé, dit_a = son heure d'ÉMISSION telle quelle, pour le reconnaître : le régisseur sait
# alors que le sélecteur l'a lu, et ne juge plus sur l'heure ce qui suit (une page en retard ne perd pas son GO).
CHAT_MOVE_DIT_A = "dit_a"
# Genre du verrou de David porté par un refus « arrete » (didier_jeu.relais, règle R3 du lot S1).
CHAT_MOVE_REPLY_VERROUS = ("console", "route", "voix")


def lire_chat_move(payload):
    """Une demande de chat_move DÉCODÉE (JSON ou brut) -> (demande, origine) — la règle de
    lecture UNIQUE du régisseur, du sélecteur et de son relais dégradé (lot S1, 25/11).
    - marche (chaîne "stop"/"go"/"pause", ou objet dont `cmd` en est une, casse et espaces
      normalisés : " STOP" est un stop — sens sûr) -> demande = la chaîne normalisée ; geste
      (tout autre objet) -> demande = l'objet TEL QUEL (`origine` comprise : la réponse au
      geste est appariée par égalité) ; autre valeur -> elle-même (invalide) ;
    - origine : `origine` de l'objet ; absente (ancienne forme) -> "david" ; présente mais hors
      CHAT_MOVE_ORIGINES -> None. Au consommateur de trancher None : un « stop » est alors lu
      « david » (un arrêt n'est jamais refusé), toute autre demande refusée."""
    if isinstance(payload, dict):
        origine = payload.get("origine", CHAT_MOVE_ORIGINE_DAVID)
        origine = origine if origine in CHAT_MOVE_ORIGINES else None
        cmd = _marche_normalisee(payload.get("cmd"))
        if cmd in CHAT_MOVE_MARCHE:
            return cmd, origine
        return payload, origine
    cmd = _marche_normalisee(payload)
    return (cmd if cmd in CHAT_MOVE_MARCHE else payload), CHAT_MOVE_ORIGINE_DAVID


# Deux messages arrivés à moins de cet écart ont pu attendre ensemble le réveil d'un programme figé (Dates.avant).
REVEIL_S = 0.1


class Dates(NamedTuple):
    """Heures (secondes époque) d'un message, None = inconnue : `emis` à l'horloge de l'émetteur, `arrive` à la nôtre."""
    emis: Optional[float] = None
    arrive: Optional[float] = None

    @property
    def dit(self):
        """L'heure où l'ordre a été dit, au plus tard : jamais après son arrivée."""
        return min((h for h in self if h is not None), default=None)

    def avant(self, arret: "Dates") -> bool:
        """Dit avant cet arrêt, venu d'un autre topic (lus dans le désordre) ? Leur arrivée le dit, à la même horloge.
        Arrivés ensemble, un programme figé en entier se réveille peut-être : l'heure d'émission compte aussi. Une
        arrivée inconnue : non."""
        if self.arrive is None or arret.arrive is None:
            return False
        return self.arrive <= arret.arrive or (self.arrive - arret.arrive < REVEIL_S and None not in (self.emis, arret.emis)
                                               and self.emis <= arret.emis)

    def dernier(self, autre: "Dates") -> "Dates":
        """Le plus récent de deux arrêts lus dans n'importe quel ordre ; une arrivée inconnue ne remplace rien."""
        return self if autre.arrive is None or autre.avant(self) else autre


def dates(info):
    """Dates d'un message d'après les `info` que rclpy passe au rappel (ns) ; vues avec le vrai rclpy le 27/12 :
    l'arrivée est juste même si le node, occupé, lit le message plus tard."""
    ns = [_heure(info.get(c)) if isinstance(info, dict) else None for c in ("source_timestamp", "received_timestamp")]
    return Dates(*(None if n is None else n / 10 ** 9 for n in ns))     # entiers : arrondi une seule fois


def lire_dit_a(payload):
    """CHAT_MOVE_DIT_A d'une demande décodée, None si absente ou illisible."""
    return _heure(payload.get(CHAT_MOVE_DIT_A)) if isinstance(payload, dict) else None


def _heure(valeur):
    """Nombre fini et positif, sinon None. Ne lève jamais : l'ordre passe même si son heure est illisible."""
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        return None
    try:
        return valeur if math.isfinite(valeur) and valeur > 0 else None
    except OverflowError:       # entier JSON démesuré
        return None


def _marche_normalisee(valeur):
    """Chaîne rognée et en minuscules (la marche du contrat n'a que des minuscules) ; tout
    autre type tel quel."""
    return valeur.strip().lower() if isinstance(valeur, str) else valeur
