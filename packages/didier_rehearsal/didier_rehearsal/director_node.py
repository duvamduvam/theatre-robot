#!/usr/bin/env python3
"""Node `director` : le RÉGISSEUR de pannes (SIM-ONLY, canal technique).

Charge un scénario YAML (validé, expansé avec sa graine), attend « start »
sur rehearsal/cmd (autostart false par défaut), puis exécute la timeline :
  relay       -> ordre au relais (rehearsal/relay_cmd), révoqué à la fin ;
  pause       -> SIGSTOP du processus (liste blanche), SIGCONT à la fin ;
  kill        -> SIGTERM de route_driver (le launch le respawne), puis
                 « route on » après reenable_delay_s si demandé — jamais tant
                 que la vitesse tenue est nulle (RELANCE SOUS ARRÊT, plus bas) ;
  speed       -> route_speed = value, puis la vitesse EN VIGUEUR à la fin
                 (dernière consigne externe, sinon paramètre `speed`, sinon
                 restore du scénario) ;
  instruction -> publie le texte sur chat_instruction (canal joué, consommé
                 par chat_node) ; si durée > 0, "" à la fin (consigne levée) ;
  chat        -> panne de conversation sur rehearsal/chat_fault, « pass » à la
                 fin (sauf phantom, ponctuel : rien à lever) ;
et JOURNALISE tout (theatre_contrats.journal, JSONL) : la frise du débrief.
MOUVEMENT À LA VOIX (lot I1, étude §13.11) : les ordres de marche que
Didier demande (rehearsal/chat_move, "go"/"stop", publiés par chat_node, relayés sur jeu/chat_move ;
le seul « stop » de David est AUSSI lu en direct, pour arrêter même sélecteur mort : T190, director.stop_direct)
sont décidés par director.VoiceMove et journalisés `voice_move` :
  resume      -> « go » pendant un arrêt vocal : la vitesse retenue revient ;
  relaunch    -> « go », route OFF par RESPAWN : état latché route_state
                 « off » ET cause latchée route_state_cause « boot » (jamais
                 « cmd » = un `off` de David, ni cause inconnue) : salve de
                 « route on », confirmée par l'état latché ;
  hold        -> « stop » : route_speed 0 TOUJOURS republié, arrêt vocal
                 TOUJOURS posé (la vitesse en
                 vigueur — celle d'une panne `speed` active le cas échéant —
                 est retenue, jamais écrasée) ; jamais filtré par
                 l'anti-rebond ;
  ignored     -> avec sa raison (invalide, rebond — « go » seulement —,
                 arret_de_david, origine_inconnue, route_off_par_david,
                 cause_inconnue, etat_inconnu, deja_en_marche ; stop direct
                 lu en retard : go_plus_recent ; « go » de David dit
                 avant son dernier stop, relayé après : stop_plus_recent, T207).
ORIGINE (lot S1, 25/11, spec-S1 §1 et §3, règle R1) : chaque demande est lue par
chat_move.lire_chat_move (anciennes formes = « david ») et `voice_move` journalise
son `origine` ; VoiceMove retient celle de l'arrêt vocal en cours. Un « stop »
relayé n'est JAMAIS ignoré, séance ou non ; un « go » de Didier ne lève qu'un arrêt de
Didier. Hors séance, seuls les GESTES d'origine « didier » sont refusés (réponse
et journal `hors_seance`), et sous un arrêt de David aussi (`arret_de_david`).
La fin de séance et l'abort GARDENT l'arrêt vocal (M2). Plus de lubie écrite au scénario
(L5-3b, T55, décidé le 05/12) : le sélecteur de jeu est le seul à produire des écarts, le
régisseur ne joue que des pannes (le paramètre `jeu`, qui les sautait, est supprimé).
RÈGLE GÉNÉRALE (défaut trouvé en sim le 22/10 : une lubie du scénario finie
par sa durée rendait la vitesse, Didier repartait contre l'ordre de David) :
tant qu'un arrêt vocal est posé, le régisseur ne publie JAMAIS de vitesse non
nulle, sauf par « go » ou levée au fader. Une panne `speed` ne publie rien
(journalisée `"suppressed_by": "voice_hold"`, active logiquement). Le fader
de David lève l'arrêt vocal sans rien publier ; abort / fin de séance annulent
une salve de relance.
« ALLER VOIR » (lot M1, spec-aller-voir.md) : au démarrage, le vocabulaire
d'objets de l'itinéraire part LATCHÉ sur rehearsal/objects (la CARTE : lue par
didier_perception, qui en fait le tableau des objets scene/objets). Un
{"cmd": "aller_voir", "objet": …, "id": …} sur rehearsal/chat_move est arbitré par
director.decide_goto — cible = l'objet du TABLEAU désigné par son `id` (lot O1, 18/11 :
plus aucune résolution de nom ici), position du tableau — et journalisé `aller_voir`
(effect accepted | unknown | no_position | route_off_by_david | no_pose | too_far | obstacle — la
pose vient de /ground_truth/odom,
SIM-ONLY). Accepté (en séance ou hors séance) : l'arrêt vocal est levé à la
vitesse du « go », puis l'ordre part sur route_goto — route_driver seul produit le Twist. « stop »
vocal et abort publient « cancel » sur route_goto (zéro franc immédiat côté
route_driver). Issue journalisée d'après l'état latché : goto_arrived,
goto_cancelled, goto_abort. Reprise : « go » ou geste du fader quand Didier
est arrêté par la manœuvre -> salve « route on » (GotoPolicy, jamais contre
un `off` de David).
ÉTAPE D'APPROCHE (S4-d suite, 10/12) : un « aller voir » qui porte "etape" (rang ≥ 1, posé par le
sélecteur seul) est arbitré pareil, puis s'arrête à max(arrêt normal, distance − 10 m)
(decisions_gestes.etape_aller_voir : une étape ne fait que RACCOURCIR le geste) ; la réponse
« accepted » porte "derniere" (cette étape finit devant l'objet). "etape" illisible -> « invalid ».
GESTES CHIFFRÉS (lot M2, spec §7.2-§7.3) : {"cmd": "tourner", "angle_deg"}
(compat "sens") et {"cmd": "avancer", "metres"} sur le même topic, arbitrés par
director.decide_turn / decide_forward, journalisés `tourner` / `avancer`
(effect accepted | invalid (+reason) | route_off_by_david | no_pose). « avancer » reste dans le
couloir du tracé (T132 : raccourci, réponse avec `bord_du_chemin` = mètres non faits). Acceptés
EXACTEMENT comme « aller voir » (hors séance compris, arrêt vocal levé,
salve annulée, GotoPolicy) ; « stop » / abort les annulent par le même
« cancel ».
« FAIRE LE TOUR » (lot M3, spec §8) : {"cmd": "tour_de", "objet", "sens"} arbitré
par director.decide_tour sur les tours du fichier FRÈRE de l'itinéraire
(<itinéraire>_tours.yaml, généré ; absent = aucun tour, tout tour_de refusé
« no_tour »), journalisé `tour_de` (effect accepted | unknown | no_tour |
invalid | route_off_by_david | no_pose | too_far), accepté EXACTEMENT comme
« aller voir ».
RÉPONSE AU GESTE (15/11) : chaque aller_voir / tourner / avancer / tour_de
arbitré publie sur rehearsal/chat_move_reply {demande, effect, reason,
source "director"} (topics.REHEARSAL_CHAT_MOVE_REPLY) — sans elle, un refus
restait muet pour le chat et Didier affirmait le geste. Le vocabulaire
d'objets porte `tour` (True si l'objet a un tour).
Les « enter » / « exit » des POI (rehearsal/poi_event) sont journalisés `poi_enter` /
`poi_exit` ; hors séance (avant START, après la fin), `poi_enter_ignored`. Ils ne
déclenchent plus rien (déclencheurs `t: poi` supprimés en L5-3b).
« start » après la fin REJOUE la séance (même timeline, `scenario_reset`).
Bat à 5 Hz sur rehearsal/heartbeat : s'il meurt, les relais retombent seuls
en passant (chien de garde côté relais, pas ici).

RELANCE SOUS ARRÊT (relecture adverse du 28/11 : STOP de David, reboot, route_driver
renaissait à la vitesse de son launch et la relance le rallumait — Didier roulait sous le
verrou de David, sans GO) : la VITESSE TENUE (director.vitesse_tenue) vaut 0 sous un arrêt
vocal, quelle que soit son origine ; sinon, sous une panne
`speed`, le MIN de sa valeur et de la vitesse en vigueur ; sinon la vitesse en vigueur.
Tant qu'elle est nulle, aucun « route on » ne part : la relance après kill reste armée sans
expirer (journal `route_reenable_held`, une fois) et part à la levée de l'arrêt (le GO de
David pour un arrêt de David) ; la salve vocale ne part pas et expire. Une manœuvre
acceptée, la fin de séance ou un « on » venu d'ailleurs ANNULENT la relance
(`route_reenable_cancelled`, by = la manœuvre | fin | route_on ; `route_reenable` n'est
écrit que pour un « on » que nous avons envoyé). À la renaissance de route_driver (cause
latchée « boot ») puis à chaque état reçu jusqu'au premier « on » ou « goto », la vitesse
tenue est republiée si elle diffère de celle du launch (journal `route_speed_retablie`) :
un STOP pressé pendant la mort de route_driver, ou un fader à 0,2, n'est pas perdu.
CORPS INDISPONIBLE (suite de la relecture du 28/11) : entre le kill de route_driver par une
panne et sa renaissance (cause latchée « boot »), tout geste est REFUSÉ (effect
« corps_indisponible », journalisé sous le nom de la commande, répondu au chat) — l'ordre
partirait dans le vide, et l'accepter annulerait la relance : Didier resterait planté pendant
que la bouche annonce un geste qui n'aura pas lieu. La relance et l'arrêt vocal restent tels quels.
SÉCURITÉ : ce node ne publie JAMAIS de Twist. Ses seuls effets sur le
mouvement passent par le relais de cmd_vel_follow (sous la télécommande, au-
dessus du deadman) et par route/route_speed (le cheminement). Il n'est jamais
dans le bringup du robot. La VOIX n'agit que par ces mêmes route /
route_speed : jamais de vitesse au-dessus de la vitesse en vigueur, jamais
de vitesse inventée, jamais de « route on » contre un `off` de David (même
après un reboot de route_driver) ; « stop » est toujours appliqué.
"""
import json
import logging
import os
import time
from collections import deque
from datetime import datetime

import rclpy
import yaml
from nav_msgs.msg import Odometry
from rclpy.node import Node
from theatre_interfaces.msg import StringTime
# Codec StringTime commun (lot L1a). `loads` là où le node a SON propre
# traitement de l'échec (strip du brut, warning + return, KeyError dans le
# même try) : chaque except est gardé tel quel, le comportement ne bouge pas.
from theatre_contrats import objets as tableau_objets
from theatre_contrats import qos, stringtime, topics
from theatre_contrats.chat_move import (CHAT_MOVE_CURSEUR_CMD, CHAT_MOVE_FORWARD_CMD, CHAT_MOVE_GOTO_CMD,
                                        CHAT_MOVE_HALTE_CMD, CHAT_MOVE_ORIGINE_DAVID, CHAT_MOVE_ORIGINE_DIDIER,
                                        CHAT_MOVE_REPLY_HALTE_REFUSEE, CHAT_MOVE_REPLY_VALEUR,
                                        CHAT_MOVE_REPLY_CORPS_INDISPONIBLE, CHAT_MOVE_DEJA_LA, CHAT_MOVE_DEJA_LA_MODES,
                                        CHAT_MOVE_REPLY_OBSTACLE, CHAT_MOVE_STOP, CHAT_MOVE_TOUR_CMD,
                                        CHAT_MOVE_TURN_CMD, CHAT_MOVE_TURN_TO_CMD, CHAT_MOVE_DIT_A, Dates, dates,
                                        lire_chat_move, lire_dit_a)
from theatre_contrats.journal import JournalWriter, make_event

from didier_corps_sur.reglages import ReglagesError, charger_reglages
from didier_rehearsal.contracts import (CAUSE_MUET, CHAT_FAULT_TOPIC, HEARTBEAT_TOPIC, INSTRUCTION_TOPIC, JOURNAL_TOPIC,
                                       OBJECTS_TOPIC, ODOM_TOPIC,
                                       RELAY_CMD_TOPIC, ROUTE_ARRET_TOPIC, ROUTE_CMD_TOPIC, ROUTE_GOTO_CANCEL, ROUTE_GOTO_HALTE,
                                       ROUTE_GOTO_RESULT_TOPIC, ROUTE_GOTO_TOPIC, ROUTE_SPEED_TOPIC, ROUTE_STATE_CAUSE_TOPIC,
                                       ROUTE_SPEED_STATE_TOPIC, ROUTE_STATE_TOPIC, ROUTE_STATES, check_domain)
from didier_rehearsal.decisions_gestes import (DERNIERE, ETAPE, GotoDecision, cap_odometrie, decide_forward, decide_goto,
                                              decide_tour, decide_turn, decide_turn_to, arret_aller_voir, objet_en_travers,
                                              flanc_corps_sur_m, garde_corps_sur_m, goto_order, move_reply, objects_payload,
                                              ordre_deja_la, rang_etape, refus_halte, BORD_DU_CHEMIN)
from didier_rehearsal.director import (MESSAGE_TYPES, Director, GotoPolicy, VoiceMove, curseur_bouge, ordre_perime, messages,
                                      route_cmd_kind, speed_factor, speed_in_effect, stop_direct, vitesse_tenue)
from didier_rehearsal.process_faults import ProcessFaultError, apply, find_pids, pause_bounded
from didier_rehearsal.rehearsal_state import rehearsal_state
from didier_rehearsal.relance_route import ReenablePolicy
from didier_rehearsal.route import RouteConfig, RouteError, load_route, load_tours, tours_path
from didier_rehearsal.scenario import ScenarioError, load_scenario


# Route OFF de David reçue moins de ce délai après un « on » que NOUS avons envoyé : les deux ont pu se croiser.
OFF_CROISE_S = 0.5
# Ce que le pilote nous apprend d'arrêté (coupure « muet », vitesse 0 à notre naissance) : un « stop » de David.
STOP_DE_DAVID = json.dumps({"cmd": CHAT_MOVE_STOP, "origine": CHAT_MOVE_ORIGINE_DAVID})


def _mono_ms() -> int:
    return int(time.monotonic() * 1000)


def _wall_ms() -> int:
    """Millisecondes MURALES (epoch) : la page scène les compare à son horloge."""
    return int(time.time() * 1000)


class DirectorNode(Node):
    def __init__(self):
        check_domain(os.environ)   # refus hors domaine 43, AVANT tout effet
        super().__init__("director")
        self.declare_parameter("scenario_file", "")
        # MÊME itinéraire que route_driver : ses POI font le vocabulaire d'« aller voir » et les
        # tours. Vide = aucun POI connu.
        self.declare_parameter("route_file", "")
        self.declare_parameter("seed", -1)           # -1 = graine du fichier
        # MÊME vitesse initiale que route_driver (même substitution du launch) :
        # la vitesse en vigueur tant qu'aucune consigne externe n'a été vue.
        self.declare_parameter("speed", 0.5)
        self.declare_parameter("autostart", False)
        self.declare_parameter("tick_hz", 10.0)
        self.declare_parameter("journal_dir", "/home/ros2_ws/log/rehearsal")
        # Relance après kill : au plus tôt min (> respawn_delay du launch, 5 s),
        # au plus tard max — ensuite la relance EXPIRE et le journal le dit.
        self.declare_parameter("reenable_min_delay_s", 6.0)
        self.declare_parameter("reenable_max_delay_s", 30.0)
        # A0-4 (22/11) : configuration du corps sûr de la machine (le MÊME fichier que le nœud
        # corps_sur : machines/sim/robot/corps_sur.yaml en sim, passé par rehearsal.launch.py).
        # « Aller voir » gare Didier hors de sa bande d'arrêt (director.garde_corps_sur_m).
        # Absente ou refusée = refus AU DÉMARRAGE : jamais de standoff deviné.
        self.declare_parameter("corps_sur_config", "")

        path = str(self.get_parameter("scenario_file").value)
        if not path:
            raise RuntimeError("scenario_file manquant")
        corps_sur_config = str(self.get_parameter("corps_sur_config").value)
        if not corps_sur_config:
            raise RuntimeError("corps_sur_config manquant (configuration du corps sûr de la machine)")
        try:
            reglages = charger_reglages(corps_sur_config, os.environ.get("ROS_DOMAIN_ID"))
            self._garde_corps_m, self._flanc_corps_m = garde_corps_sur_m(reglages), flanc_corps_sur_m(reglages)
        except (ReglagesError, ValueError) as e:
            raise RuntimeError(f"corps sûr illisible ({corps_sur_config}) : {e}") from e
        route_file = str(self.get_parameter("route_file").value)
        self._pois = self._trace = ()   # POI de l'itinéraire (« aller voir », lot M1) et son tracé (couloir, S4-f)
        self._tours = {}       # nom de POI -> Tour (lot M3) ; vide = aucun « faire le tour »
        if route_file:
            with open(route_file, encoding="utf-8") as f:
                try:
                    route = load_route(yaml.safe_load(f))
                except RouteError as e:
                    raise RuntimeError(f"itinéraire invalide ({route_file}) : {e}") from e
            self._pois, self._trace = route.pois, route.waypoints
            # Fichier FRÈRE généré (tools/compute_tours.py). Absent = aucun
            # tour, pas une erreur (itinéraire rue) ; présent mais faux ou
            # désynchronisé = refus au démarrage, comme l'itinéraire.
            tours_file = tours_path(route_file)
            if os.path.exists(tours_file):
                with open(tours_file, encoding="utf-8") as f:
                    try:
                        self._tours = load_tours(yaml.safe_load(f), route.pois)
                    except RouteError as e:
                        raise RuntimeError(f"tours invalides ({tours_file}) : {e}") from e
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        seed = int(self.get_parameter("seed").value)
        try:
            self.scenario = load_scenario(data, seed=None if seed < 0 else seed)
        except ScenarioError as e:
            raise RuntimeError(f"scénario invalide ({path}, itinéraire {route_file or 'aucun'}) : {e}") from e
        self.director = Director(self.scenario)
        self.reenable = ReenablePolicy(
            min_delay_s=float(self.get_parameter("reenable_min_delay_s").value),
            max_delay_s=float(self.get_parameter("reenable_max_delay_s").value))
        self._paused = {}   # process -> pids gelés (pour l'abort / le finally)
        # Vitesse de cheminement (route_speed), vue du régisseur :
        #  - _own_speed : textes que NOUS venons de publier ; un node reçoit ses
        #    propres publications, leur écho ne doit pas passer pour le fader.
        #    Bornée : un écho perdu ne laisse pas une file grossir sans fin ;
        #  - _external_speed : dernière consigne EXTERNE (fader, page), None
        #    tant qu'aucune n'a été vue.
        self._initial_speed = speed_factor(self.get_parameter("speed").value)
        self._own_speed = deque(maxlen=16)
        self._pilote_a_zero = self._pilote_lu = False   # route_speed_state : la vitesse que le pilote applique, et si nous l'avons lue
        self._external_speed = None
        self._curseur = self._initial_speed   # position du curseur au dernier geste de David (curseur_bouge)
        self._t_on = None   # instant de notre dernier « route on », None = aucun, ou déjà suivi d'un off redit
        self._t_go_david = None   # arrivée du dernier « go » de David traité (stop_direct)
        self._go_david_dit = None    # heure où il a été dit, None = inconnue (T207)
        self._stop_david = Dates()   # dernier « stop » de David lu en direct (ordre_perime)
        self._stops_relayes = deque(maxlen=20)   # heures d'émission des derniers que le sélecteur a relayés, donc lus
        # Relance sous arrêt (28/11) : True entre la cause latchée « boot » (route_driver
        # (re)né, à la vitesse de SON launch) et le premier état où il peut rouler (« on » ou
        # « goto ») — la vitesse tenue est rétablie au boot puis à CHAQUE état reçu entre-temps
        # (ré-essai borné par les états de route_driver, _retablir_vitesse).
        self._renaissance = False
        # Corps indisponible (28/11) : True entre le kill de route_driver par une panne et sa
        # renaissance (cause latchée « boot ») — un geste accepté partirait dans le vide.
        self._route_driver_mort = False
        # T123 (15/12) : `voice_relaunch_waiting` déjà journalisé pour la salve en cours.
        self._salve_attente_dite = False
        # Ordres de marche de Didier (lot I1) : arrêt vocal, anti-rebond et
        # salve de relance vivent dans la logique pure.
        self.voice = VoiceMove()
        # « Aller voir » (lot M1) : la manœuvre que nous avons ordonnée, et la
        # dernière pose vérité terrain (x, y, instant monotone) pour la borne
        # de distance — refus si plus vieille que le seuil du suivi.
        self.goto_policy = GotoPolicy()
        self._pose = None
        self._tableau = None   # theatre_contrats.objets.Tableau (scene/objets), None = jamais reçu
        self._tableau_at = None   # time.monotonic() de sa réception (péremption, cf. _tableau_frais)

        journal_dir = str(self.get_parameter("journal_dir").value)
        os.makedirs(journal_dir, exist_ok=True)
        # Un fichier par démarrage, horodatage à la ms + PID : aucun autre
        # écrivain ne peut s'y entrelacer (contrat JournalWriter).
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f")[:-3]
        self.journal_path = os.path.join(journal_dir, f"{stamp}_{os.getpid()}_{self.scenario.name}.jsonl")
        self._journal_file = open(self.journal_path, "x", encoding="utf-8")
        self._journal = JournalWriter(self._journal_file)

        self.pub_heartbeat = self.create_publisher(StringTime, HEARTBEAT_TOPIC, 10)
        self.pub_relay = self.create_publisher(StringTime, RELAY_CMD_TOPIC, 10)
        self.pub_instruction = self.create_publisher(StringTime, INSTRUCTION_TOPIC, 10)
        self.pub_route = self.create_publisher(StringTime, ROUTE_CMD_TOPIC, 10)
        self.pub_speed = self.create_publisher(StringTime, ROUTE_SPEED_TOPIC, 10)
        # Arrêt vocal tenu, verrou chez le pilote ; rien à la naissance (contracts.ROUTE_ARRET_TOPIC).
        self.pub_arret = self.create_publisher(StringTime, ROUTE_ARRET_TOPIC, qos.latched())
        self._arret_dit = False
        self.pub_chat_fault = self.create_publisher(StringTime, CHAT_FAULT_TOPIC, 10)
        # Ordres de manœuvre à route_driver. VOLATILE (un vieil ordre ne doit
        # pas rejouer) ; jamais de Twist ici.
        self.pub_goto = self.create_publisher(StringTime, ROUTE_GOTO_TOPIC, 10)
        # Réponse à CHAQUE geste arbitré (accepté ou refusé, 15/11) : le chat
        # dit le refus en personnage au lieu d'affirmer un geste qui n'a pas eu
        # lieu ; le sélecteur de jeu clôt son engagement. VOLATILE.
        self.pub_reply = self.create_publisher(StringTime, topics.REHEARSAL_CHAT_MOVE_REPLY, 10)
        # Vocabulaire d'objets pour chat_node : LATCHÉ (chat_node relancé après
        # nous le reçoit quand même).
        self.pub_objects = self.create_publisher(
            StringTime, OBJECTS_TOPIC, qos.latched())
        # État de séance pour la page scène : LATCHÉ (TRANSIENT_LOCAL, depth 1) pour
        # qu'une page ouverte APRÈS le START voie quand même l'état courant.
        self.pub_state = self.create_publisher(
            StringTime, topics.REHEARSAL_STATE,
            qos.latched())
        # Journal en direct pour la page scène (« Coulisses ») : VOLATILE, jamais latché.
        self.pub_journal = self.create_publisher(StringTime, JOURNAL_TOPIC, 10)
        self._last_state = None   # dernier payload publié : pas de republication identique
        self.create_subscription(StringTime, topics.REHEARSAL_CMD, self._on_cmd, 10)
        self.create_subscription(StringTime, topics.REHEARSAL_POI_EVENT, self._on_poi_event, 10)
        # On ÉCOUTE le topic route (y compris nos propres ordres) : c'est ce qui
        # permet de ne jamais relancer la route contre un `off` de David.
        self.create_subscription(StringTime, ROUTE_CMD_TOPIC, self._on_route_cmd, 10)
        # On ÉCOUTE route_speed : la vitesse en vigueur (rendue à la fin d'un
        # speed) et le geste de David au fader qui lève un arrêt vocal.
        self.create_subscription(StringTime, ROUTE_SPEED_TOPIC, self._on_route_speed, 10)
        self._coupe_muet = False    # le pilote a coupé (« muet »), rien n'a roulé depuis
        self.create_subscription(StringTime, ROUTE_SPEED_STATE_TOPIC, self._on_route_speed_state, qos.latched())
        # État LATCHÉ publié par route_driver : la source de vérité pour armer
        # une relance (QoS TRANSIENT_LOCAL des DEUX côtés, sinon pas de latch).
        self.create_subscription(StringTime, ROUTE_STATE_TOPIC, self._on_route_state,
                                 qos.latched())
        # CAUSE latchée de cet état ("boot" | "cmd", revue I1) : seule source
        # qui dise si une route OFF l'est par reboot ou par David — même QoS.
        self.create_subscription(StringTime, ROUTE_STATE_CAUSE_TOPIC, self._on_route_cause,
                                 qos.latched())
        # Ordres de marche de Didier, lus À LA SORTIE du sélecteur (L5-3, sans remap ; la bouche en direct :
        # le seul « stop » de David, T190). VOLATILE : un ordre ancien rejoué au démarrage ferait repartir Didier.
        self.create_subscription(StringTime, topics.JEU_CHAT_MOVE, self._on_chat_move, 10)
        self.create_subscription(StringTime, topics.REHEARSAL_CHAT_MOVE, self._on_stop_direct, 10)
        self.create_subscription(StringTime, topics.JEU_CONSOLE, self._on_stop_direct, 10)     # STOP des pages, télécommande
        # Pose vérité terrain (SIM-ONLY) : seulement pour la borne de distance d'« aller voir ».
        self.create_subscription(Odometry, ODOM_TOPIC, self._on_odom, 1)   # T307 : la dernière mesure seule
        # Tableau des objets (lot O1, 18/11) : un geste vers un objet le désigne par son `id`,
        # résolu UNE fois par la bouche ou le sélecteur ; la régie y lit la position. LATCHÉ
        # des deux côtés (didier_perception/objets_node le publie latché).
        self.create_subscription(
            StringTime, topics.SCENE_OBJETS, self._on_scene_objets,
            qos.latched())
        # Issue détaillée d'une manœuvre (raison d'abandon) : journal seulement.
        self.create_subscription(StringTime, ROUTE_GOTO_RESULT_TOPIC, self._on_goto_result, 10)
        self.create_timer(0.2, lambda: self.pub_heartbeat.publish(StringTime(msg="1", time=0, anim=False)))
        self.create_timer(1.0 / float(self.get_parameter("tick_hz").value), self._tick)

        # La timeline tirée au CHARGEMENT (load_scenario) : le journal la dit.
        self.log("scenario_loaded", {"name": self.scenario.name, "seed": self.scenario.seed,
                                     "duration_s": self.scenario.duration_s,
                                     "timeline": [{"id": f.id, "type": f.type, "t_s": f.t_s,
                                                   "duration_s": f.duration_s, "params": f.params}
                                                  for f in self.scenario.faults]})
        self.get_logger().info(f"régisseur prêt : « {self.scenario.name} », graine {self.scenario.seed}, "
                               f"{len(self.scenario.faults)} pannes, journal {self.journal_path}")
        self._publish_state()   # état initial (« attente ») latché dès le démarrage
        self.pub_objects.publish(StringTime(msg=objects_payload(self._pois, self._tours), time=0, anim=False))
        if bool(self.get_parameter("autostart").value):
            self._start()

    # --- journal ------------------------------------------------------------
    def log(self, type_: str, payload: dict) -> None:
        self.get_logger().info(f"{type_} {json.dumps(payload, ensure_ascii=False)[:160]}")
        try:
            self._journal.append(make_event(_mono_ms(), "director", type_, payload))
        except OSError as e:
            # Disque plein, fichier disparu : le journal est perdu, PAS le
            # régisseur (il doit rester vivant pour révoquer ses pannes).
            self.get_logger().error(f"journal inécrivable : {e}")
        # Même doctrine que l'OSError ci-dessus : le flux en direct est un confort
        # d'affichage, son échec ne doit JAMAIS tuer le régisseur.
        try:
            texte = json.dumps({"type": type_, "payload": payload, "t_ms": _wall_ms()}, ensure_ascii=False)
            self.pub_journal.publish(StringTime(msg=texte, time=0, anim=False))
        except Exception as e:
            self.get_logger().error(f"{JOURNAL_TOPIC} : {e!r}")

    # --- commandes ----------------------------------------------------------
    def _on_cmd(self, msg: StringTime):
        cmd = msg.msg.strip().strip('"')
        if cmd == "start":
            self._start()
        elif cmd in ("stop", "abort"):
            self._abort(cmd)
        else:
            self.get_logger().warning(f"rehearsal/cmd ignoré : {msg.msg!r}")

    def _start(self):
        if self.director.started and not self.director.ended:
            self.get_logger().warning("scénario déjà démarré")
            return
        if self.director.ended:
            # Séance finie (durée, stop, abort) : « start » la REJOUE — même
            # timeline (graine et tirages du chargement), ordonnanceur neuf.
            # Avant : ignoré avec un simple warning, le START semblait perdu.
            self.director = Director(self.scenario)
            self.log("scenario_reset", {"reason": "restart"})
        self.director.start(time.monotonic())
        self.log("scenario_start", {"name": self.scenario.name, "seed": self.scenario.seed})
        self._publish_state()

    def _on_route_state(self, msg: StringTime, info: dict):
        state, now = msg.msg.strip().strip('"'), time.monotonic()
        if self._renaissance and state in ROUTE_STATES:
            # Chaque état depuis la renaissance (le « off » du boot, puis « on » d'une relance,
            # d'une salve ou d'une Route ON de David, ou « goto » d'une manœuvre) : la vitesse
            # tenue repart APRÈS lui — le 0 publié à la renaissance a pu se perdre pendant la
            # découverte DDS. Fin du ré-essai au premier état où Didier peut rouler.
            if state in ("on", "goto"):
                self._renaissance = False
            self._retablir_vitesse(state)
        self._coupe_muet = self._coupe_muet and state == "off"     # le pilote renaît « off » : un seul go suffit encore
        confirmed = self.reenable.note_state(state, now, dates(info).emis)
        if confirmed:
            # Journalisé SEULEMENT sur confirmation par l'état latché d'un « on » que NOUS
            # avons envoyé.
            self.log("route_reenable", {"after_kill": confirmed})
        superseded = self.reenable.pop_superseded()
        if superseded:
            self.log("route_reenable_cancelled", {"after_kill": superseded, "by": "route_on"})
        if self.voice.note_state(state):
            # Relance VOCALE : même règle, confirmée par l'état latché seulement.
            self.log("voice_relaunch_confirmed", {})
        event = self.goto_policy.note_state(state, self._speed_in_effect(0.0))
        if event is not None:
            self.log(*event)
        self._go_differe_step()

    def _go_differe_step(self):
        """Le pivot de la lubie a fini : le « go » reçu pendant lui (ou juste avant notre
        `arrived`) part MAINTENANT en reprise (GotoPolicy, GO DIFFÉRÉ). Appelé à l'état latché
        ET à route_goto_result (l'issue d'un `off` peut arriver après lui)."""
        differe = self.goto_policy.go_differe_du(self.reenable.latched_state, self.reenable.off_by_cmd)
        if differe is not None:
            self.log("goto_rejoin", {"by": "go_differe", "origine": differe})
            self.voice.arm_relaunch(time.monotonic())
            self._voice_relaunch_step(time.monotonic())

    def _on_route_cmd(self, msg: StringTime, info: dict):
        # Décodé comme route_driver le décode (off = "off"/false/0/"0") : tous annulent les relances.
        cmd = route_cmd_kind(msg.msg)
        if cmd is None:
            return
        self.reenable.note_route_cmd(cmd)
        if self.voice.note_route_cmd(cmd):
            self.log("voice_relaunch_cancelled", {"by": "route_off"})
        event = self.goto_policy.note_route_cmd(cmd)
        if event is not None:
            self.log(*event)
        if cmd == "off" and self._t_on is not None and self._arrivee(info) - self._t_on <= OFF_CROISE_S:
            self._redire_off()

    @staticmethod
    def _arrivee(info: dict) -> float:
        """Instant (monotone) où un message est ARRIVÉ : occupé, le régisseur le lit parfois bien après (T191). Sans date : à l'instant."""
        return time.monotonic() - (max(0.0, time.time() - recu / 1e9) if (recu := info.get("received_timestamp")) else 0.0)

    def _envoyer_on(self, qui: str) -> None:
        """Seul endroit d'où le régisseur rallume la route (salve vocale, relance après kill) : jamais contre
        un `off` de David, relu ici. T123 : vitesse tenue d'abord (route_speed peut-être pas apparié)."""
        if self.reenable.off_by_cmd:
            return
        self._retablir_vitesse("avant_on")
        self._t_on = time.monotonic()
        self.pub_route.publish(StringTime(msg="on", time=0, anim=False))
        self.get_logger().info(f"{qui} : « on » envoyé")

    def _redire_off(self) -> None:
        """Route OFF de David croisée avec notre « on » : route_driver a pu les recevoir dans l'ordre inverse,
        et rouler contre lui. L'off est redit une fois, derrière notre « on » (même émetteur : l'ordre tient) ;
        son écho rétablit off_by_cmd et ne se redit pas. Une Route ON de David reçue après, elle, rallume."""
        self._t_on = None
        try:
            self.pub_route.publish(StringTime(msg="off", time=0, anim=False))
            self.log("route_off_redit", {"raison": "croise_avec_notre_on"})
        except Exception as e:   # un callback qui lève tue le node : jamais ici
            self.get_logger().error(f"route off redit : {e!r}")

    def _on_route_cause(self, msg: StringTime, info: dict):
        """Contrat route_driver : json.dumps de ROUTE_STATE_CAUSES ; brut toléré."""
        try:
            cause = stringtime.loads(msg.msg)
        except (ValueError, TypeError):
            cause = msg.msg.strip()
        naissance = self.reenable.cause is None
        self.reenable.note_cause(cause, dates(info).emis)
        if cause == "cmd" and self.voice.note_route_cmd("off"):
            self.log("voice_relaunch_cancelled", {"by": "route_off"})
        # Boot ou `off` par commande : la manœuvre n'est plus la nôtre (GotoPolicy).
        self.goto_policy.note_cause(cause)
        if cause == CAUSE_MUET:
            self._coupe_muet = True
            # Notre silence a fait couper la route : un « stop » de David, daté de la coupure (ordres d'avant périmés),
            # ou sans date s'il est lu à notre naissance : aucun ordre ne nous attendait, l'horloge de David peut retarder.
            self._on_stop_direct(StringTime(msg=STOP_DE_DAVID, time=0, anim=False), {} if naissance else info)
        if cause == "boot":
            # route_driver (re)né : il reçoit de nouveau les gestes (_corps_indisponible).
            self._route_driver_mort = False
            # route_driver (re)né à la vitesse de son launch : un STOP pressé pendant sa mort
            # est parti dans le vide. La vitesse tenue est rétablie tout de suite, et encore
            # à chaque état reçu jusqu'au premier « on » / « goto » (_on_route_state).
            self._renaissance = True
            self._retablir_vitesse("boot")

    def _vitesse_tenue(self) -> float | None:
        """director.vitesse_tenue sur l'état du node (arrêt vocal, panne `speed`, vitesse en
        vigueur)."""
        fault = self.director.active_fault("speed")
        return vitesse_tenue(arret_vocal=self.voice.hold_before is not None,
                             panne_speed=fault.params["value"] if fault is not None else None,
                             en_vigueur=speed_in_effect(self._external_speed, self._initial_speed, None))

    def _arret_tenu(self) -> bool:
        """Vitesse tenue nulle : aucun « route on » ne part (relance après kill, salve vocale)."""
        return self._vitesse_tenue() == 0

    def _retablir_vitesse(self, quand: str) -> None:
        """Republie la vitesse tenue si elle diffère de celle du launch, la seule que connaisse un
        route_driver qui vient de naître (`quand` : « boot », l'état reçu, ou « avant_on » tant que la
        renaissance n'est pas confirmée, T123). Journal `route_speed_retablie`. Ne lève jamais (callback)."""
        try:
            v = self._vitesse_tenue()
            if v is None or v == self._initial_speed or (quand == "avant_on" and not self._renaissance):
                return
            self._publish(ROUTE_SPEED_TOPIC, json.dumps(v))
            self.log("route_speed_retablie", {"quand": quand, "speed": v})
        except Exception as e:   # un callback qui lève tue le node : jamais ici
            self.get_logger().error(f"rétablissement de route_speed : {e!r}")

    def _on_goto_result(self, msg: StringTime):
        """Contrat route_driver : JSON {name, result, reason, travelled} -> journal `goto_result`."""
        try:
            payload = stringtime.loads(msg.msg)
        except (ValueError, TypeError):
            self.get_logger().warning(f"route_goto_result illisible : {msg.msg!r}")
            return
        self.log("goto_result", payload)
        self.goto_policy.note_result(payload)
        self._go_differe_step()

    def _on_scene_objets(self, msg: StringTime):
        """Tableau des objets : illisible -> warning, le précédent est gardé."""
        try:
            self._tableau = tableau_objets.decoder(msg.msg)
        except ValueError as e:
            self.get_logger().warning(f"{topics.SCENE_OBJETS} refusé : {e}")
            return
        self._tableau_at = time.monotonic()
        alerte = tableau_objets.avertissement(self._tableau)
        if alerte:
            self.get_logger().warning(f"{topics.SCENE_OBJETS} : {alerte}")

    def _tableau_frais(self, now: float):
        """Le tableau s'il a moins de tableau_objets.PEREMPTION_S (écrivain vivant), sinon None :
        un geste vers un objet est alors refusé « unknown » — jamais la position d'un tableau
        figé (revue O1, 19/11 : même péremption chez les quatre lecteurs)."""
        if self._tableau_at is None or now - self._tableau_at > tableau_objets.PEREMPTION_S:
            return None
        return self._tableau

    def _on_odom(self, msg):
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        # Le CAP est gardé depuis S2c (« se tourner vers ») : c'est la seule décision qui en a
        # besoin. Les autres lisent _fresh_pose (x, y) et ne changent pas. Quaternion nul ou
        # abîmé : cap None (cap_odometrie), « se tourner vers » refuse alors « no_pose ».
        self._pose = (p.x, p.y, time.monotonic(), cap_odometrie(q.x, q.y, q.z, q.w))

    def _on_route_speed(self, msg: StringTime):
        """route_speed vu sur le topic. NOS publications (speed, arrêt vocal) sont
        reconnues à leur texte exact et ignorées — limite : une source externe
        qui publierait le MÊME texte pendant que notre écho est en vol serait
        prise pour lui. Les consignes EXTERNES (fader du boîtier, page scène)
        donnent la vitesse en vigueur et peuvent LEVER un arrêt vocal : le
        boîtier peut ré-émettre en continu sa position (jitter d'ADC compris),
        la page n'envoie qu'au changement — seul un écart > EXTERNAL_SPEED_DELTA
        de la vitesse retenue est un geste de David (VoiceMove.fader)."""
        if msg.msg in self._own_speed:
            self._own_speed.remove(msg.msg)
            return
        value = speed_factor(msg.msg)
        if value is None:
            return   # illisible : route_driver l'ignore aussi
        self._external_speed = value
        bouge = curseur_bouge(value, self._curseur)
        if bouge:
            # Dit au sélecteur AVANT toute reprise ci-dessous : un bug joué doit tomber.
            self._curseur = value
            self._reply({"cmd": CHAT_MOVE_CURSEUR_CMD, "origine": CHAT_MOVE_ORIGINE_DAVID}, "accepted",
                        **{CHAT_MOVE_REPLY_VALEUR: value})
        if bouge and self.voice.fader(value):
            # Le fader reste maître : David vient de fixer la vitesse, l'arrêt
            # vocal est levé SANS rien publier (seuil EXTERNAL_SPEED_DELTA).
            self.log("voice_hold_released", {"by": "fader", "value": value})
        elif value and self.voice.hold_before is not None:
            # La même position redite (gigue du boîtier) n'est pas un geste : l'arrêt tient (route_arret), le pilote
            # oublie cette valeur, sauf comme position du curseur.
            self._publish(ROUTE_SPEED_TOPIC, json.dumps(0))
        self._publish_state()   # arrêt levé, ou curseur mis à 0 ou relevé
        if self.goto_policy.fader_rejoins(value, self.reenable.latched_state, self.reenable.off_by_cmd):
            # Didier arrêté devant l'objet, David bouge le fader : il rejoint la route.
            self.log("goto_rejoin", {"by": "fader", "value": value})
            self.voice.arm_relaunch(time.monotonic())
            self._voice_relaunch_step(time.monotonic())

    def _on_route_speed_state(self, msg: StringTime):
        """La vitesse du pilote. À notre naissance (T280) : relancé seul, nous avons oublié le curseur
        de David. Arrêt tenu chez lui (`arret`), ou à 0 sans que ce soit le curseur : un « stop » le tenait, il est repris."""
        try:
            etat = stringtime.loads(msg.msg)
            vitesse, derniere = speed_factor(etat["vitesse"]), speed_factor(etat["derniere"])
        except (ValueError, TypeError, KeyError) as e:
            self.get_logger().warning(f"{ROUTE_SPEED_STATE_TOPIC} illisible : {msg.msg!r} ({e!r})")
            return
        self._pilote_a_zero = vitesse == 0
        naissance, self._pilote_lu = not self._pilote_lu, True
        if derniere is None or (self._external_speed is not None and not (
                naissance and self.voice.hold_before is None)):
            return      # déjà lue
        if self._external_speed is None:        # sinon : David vient de redire sa vitesse, elle prime
            self._external_speed = self._curseur = derniere
        if etat.get("arret") or vitesse == 0 != derniere:
            self._on_stop_direct(StringTime(msg=STOP_DE_DAVID, time=0, anim=False), {})

    def _on_poi_event(self, msg: StringTime):
        """Contrat route_driver : JSON {"poi", "event": enter|exit, "distance"}.
        Journalisé seulement (la frise du débrief) : plus aucun déclencheur POI (L5-3b)."""
        try:
            ev = stringtime.loads(msg.msg)
            poi, kind = str(ev["poi"]), ev["event"]
        except (ValueError, TypeError, KeyError) as e:
            self.get_logger().warning(f"poi_event illisible : {msg.msg!r} ({e!r})")
            return
        payload = {"poi": poi, "distance": ev.get("distance")}
        if kind == "enter":
            if not self.director.started or self.director.ended:
                # Hors séance : journalisé à part (frise du débrief).
                reason = "ended" if self.director.ended else "before_start"
                self.log("poi_enter_ignored", {"poi": poi, "reason": reason})
                return
            self.log("poi_enter", payload)
        elif kind == "exit":
            self.log("poi_exit", payload)
        else:
            self.get_logger().warning(f"poi_event : événement inconnu {kind!r}")

    def _on_stop_direct(self, msg: StringTime, info: dict):
        """La bouche et la console en direct (T190, T279 ; règle : director.stop_direct) : le seul « stop » de David, traité comme
        celui que le sélecteur relaie. Les deux arrivent d'ordinaire : le second redit le même arrêt."""
        try:
            stop = dates(info)
            dit = stop.arrive or stop.emis      # à NOTRE horloge, celle de dit_a
            effet = stop_direct(stringtime.decode_or_raw(msg.msg.strip(), topics.REHEARSAL_CHAT_MOVE),
                                self._arrivee(info), self._t_go_david, dit, self._go_david_dit)
        except Exception as e:   # un callback qui lève tue le node : jamais ici
            self.get_logger().error(f"stop direct {msg.msg!r} : {e!r}")
            return
        if effet is not None and dit is not None:
            self._stop_david = stop
        if effet is not None and stop.emis in self._stops_relayes:
            return      # déjà obéi, relayé : relu après un go, il l'annulerait
        if effet == "arret":
            self._on_chat_move(msg, info)
        elif effet == "perime":
            self.log("voice_move", {"cmd": "stop", "origine": CHAT_MOVE_ORIGINE_DAVID, "effect": "ignored",
                                    "reason": "go_plus_recent"})

    def _on_chat_move(self, msg: StringTime, info: dict):
        """Ordre de marche demandé (lot I1 ; lu sur jeu/chat_move depuis L5-3 : toujours le
        sélecteur, sauf le « stop » de David, _on_stop_direct). Contrat (lot S1) : {"cmd", "origine"} ou un geste, lus par
        chat_move.lire_chat_move ; anciennes formes json.dumps("go"|"stop") et
        brut tolérés (salve de test à la main). Tout est journalisé `voice_move`,
        ignorés compris. Un geste est d'abord jugé sur son origine (_geste_refuse) ; geste ou « go » de David,
        sur l'heure où il l'a dit (director.ordre_perime, T207)."""
        try:
            raw = msg.msg.strip()
            demande = stringtime.decode_or_raw(raw, topics.JEU_CHAT_MOVE)
            dit_a = lire_dit_a(demande)
            if isinstance(demande, dict):       # la réponse redit la demande SANS son heure (appariée par égalité)
                demande.pop(CHAT_MOVE_DIT_A, None)
            cmd, origine = lire_chat_move(demande)
            go_david = cmd == "go" and origine == CHAT_MOVE_ORIGINE_DAVID
            if cmd == "stop" and dit_a is not None:
                self._stops_relayes.append(dit_a)
            stop = self._stop_david
            # Relayé, ce stop a été lu par le sélecteur : ce qui le suit ici a été décidé en le sachant.
            lu = stop.emis in self._stops_relayes
            perime = not lu and ordre_perime(dit_a, stop.arrive or stop.emis)
            gestes = {CHAT_MOVE_GOTO_CMD: self._aller_voir, CHAT_MOVE_TURN_CMD: self._geste,
                      CHAT_MOVE_FORWARD_CMD: self._geste, CHAT_MOVE_TOUR_CMD: self._tour_de,
                      CHAT_MOVE_TURN_TO_CMD: self._tourner_vers}
            geste = gestes.get(cmd.get("cmd")) if isinstance(cmd, dict) else None
            if isinstance(cmd, dict) and cmd.get("cmd") == CHAT_MOVE_HALTE_CMD:
                if not self._corps_indisponible(cmd, origine):
                    self._halte(cmd, origine)
            elif geste is not None:
                if not self._geste_refuse(cmd, origine, perime) and not self._corps_indisponible(cmd, origine):
                    geste(cmd)
            elif go_david and perime:
                self.log("voice_move", {"cmd": cmd, "origine": origine, "effect": "ignored",
                                        "reason": "stop_plus_recent"})
            else:
                self._voice_move(cmd, origine)   # tout autre objet JSON : « invalide », journalisé
                if go_david:
                    self._t_go_david, self._go_david_dit = self._arrivee(info), dit_a
        except Exception as e:   # un callback qui lève tue le node : jamais ici
            self.get_logger().error(f"chat_move {msg.msg!r} : {e!r}")
        # Y compris après un échec de publication : l'arrêt vocal a pu être
        # posé, relâché ou conservé -- l'état publié suit le VRAI état.
        self._publish_state()

    def _en_seance(self) -> bool:
        return self.director.started and not self.director.ended

    def _geste_refuse(self, intent: dict, origine, perime: bool) -> bool:
        """Geste de David dit avant son dernier stop (`perime`, T207), ou geste d'origine « didier » hors
        séance ou sous un arrêt de David (VoiceMove.geste_refuse, lot S1 R1) : journalisé sous le nom de la commande et répondu au chat
        (sinon Didier affirmerait le geste). -> True si refusé."""
        raison = "arret_de_david" if perime else self.voice.geste_refuse(origine, self._en_seance())
        if raison is None:
            return False
        self.log(intent["cmd"], {"effect": raison, "origine": origine})
        self._reply(intent, raison)
        return True

    def _corps_indisponible(self, intent: dict, origine) -> bool:
        """Geste reçu pendant que route_driver est mort (tué par une panne, pas encore rené) :
        refusé « corps_indisponible », journalisé et répondu comme _geste_refuse. Rien d'autre :
        ni l'arrêt vocal ni la relance après kill ne bougent (l'accepter annulait la relance, et
        l'ordre partait dans le vide). -> True si refusé."""
        if not self._route_driver_mort:
            return False
        self.log(intent["cmd"], {"effect": CHAT_MOVE_REPLY_CORPS_INDISPONIBLE, "origine": origine})
        self._reply(intent, CHAT_MOVE_REPLY_CORPS_INDISPONIBLE)
        return True

    def _voice_context(self) -> float:
        """-> vitesse EN VIGUEUR telle que la voix et l'acceptation d'un « aller voir » la
        raisonnent."""
        fault = self.director.active_fault("speed")
        if fault is not None:
            # Panne `speed` (batterie) active : SA valeur est la vitesse en
            # vigueur — retenue au « stop », plafond au « go » (revue I1 :
            # sinon « go » rendait le fader, au-dessus de la batterie) —,
            # sans jamais dépasser le fader, que David a pu baisser depuis.
            return min(fault.params["value"], self._speed_in_effect(0.0))
        # Vitesse inconnue (aucune consigne, paramètre `speed` illisible) :
        # 0 — jamais de vitesse inventée.
        return self._speed_in_effect(0.0)

    def _voice_move(self, cmd, origine):
        now = time.monotonic()
        relaunching = self.voice.relaunching
        had_hold = self.voice.hold_before is not None
        hold_avant, origine_avant = self.voice.hold_before, self.voice.hold_origine   # T123 (3)
        in_effect = self._voice_context()
        latched = self.reenable.latched_state
        perime = self._route_driver_mort and self._en_seance() and not self.reenable.pending()   # T123
        decision = self.voice.decide(
            cmd, now,
            # Manœuvre en cours : Didier est déjà en marche (« go » sans effet).
            route_on=not perime and (self.reenable.route_on or latched == "goto"),
            relaunch_refusal=self.reenable.voice_relaunch_refusal(corps_mort=perime),
            speed_in_effect=in_effect,
            rejoin=self.goto_policy.rejoin_allowed(latched, self.reenable.off_by_cmd),
            origine=origine,
            # T123 (15/12) : le « go » qui lève l'arrêt relance aussi la route, EN SÉANCE seulement (hors
            # séance : gardé tel quel, décision de David du 15/12 ; test_fin_de_seance_vide_la_relance_retenue).
            # Pas si une relance après kill attend : elle part seule à la levée (sinon « superseded »).
            relance_a_la_levee=(self._en_seance() or self._coupe_muet) and not self.reenable.pending())
        payload = {"cmd": cmd, "origine": origine, "effect": decision.effect}
        if decision.reason is not None:
            payload["reason"] = decision.reason
        if (decision.reason == "deja_en_marche"
                and self.goto_policy.differer_go(origine, latched)):
            # Pivot d'une lubie en cours : ce « go » n'est pas perdu, il partira à son issue.
            payload["differe"] = True
        elif (decision.reason == "deja_en_marche" and origine == CHAT_MOVE_ORIGINE_DAVID and self._pilote_a_zero
                and self._vitesse_tenue()):
            # Notre 0 (curseur redit sous l'arrêt) a croisé le vrai geste de David : le pilote y est resté.
            self._publish(ROUTE_SPEED_TOPIC, json.dumps(self._vitesse_tenue()))
        if decision.rejoin:
            payload["rejoin"] = True
        self.log("voice_move", payload)
        if relaunching and not self.voice.relaunching and decision.effect != "relaunch":
            self.log("voice_relaunch_cancelled", {"by": "stop"})
        if decision.effect == "hold":
            # « stop » abandonne aussi toute manœuvre « aller voir » : cancel
            # TOUJOURS publié, AVANT le 0 (zéro franc immédiat côté route_driver,
            # idempotent sans manœuvre — l'état latché peut avoir du retard).
            self.goto_policy.cancel("stop")
            self.pub_goto.publish(StringTime(msg=json.dumps(ROUTE_GOTO_CANCEL), time=0, anim=False))
        if decision.effect in ("hold", "resume"):
            try:
                self._publish(ROUTE_SPEED_TOPIC, json.dumps(decision.speed))
            except Exception:
                if decision.effect == "hold" and not had_hold:
                    # « 0 » jamais parti : pas d'arrêt vocal fantôme posé par
                    # CET ordre (un « go » suivant rendrait une vitesse alors
                    # que Didier n'a jamais été arrêté). Un arrêt déjà posé
                    # avant, lui, reste.
                    self.voice.release_hold()
                elif decision.effect == "resume":
                    # T123 (3) : go ANNULÉ entier (arrêt vocal remis, salve armée par lui annulée) :
                    # ni « on » maintenant ni au tick, et le go suivant refait vitesse puis « on ».
                    self.voice.annuler_levee(hold_avant, origine_avant, relaunching)
                    self.log("voice_move_echec",
                             {"cmd": cmd, "origine": origine, "raison": "vitesse_non_publiee"})
                raise
        elif decision.effect == "relaunch":
            self._voice_relaunch_step(now)   # premier « on » tout de suite, la suite au tick
        # T123 (3) : la vitesse rendue part AVANT le premier « on » (sinon la route repart sous le 0
        # de l'arrêt) ; si elle n'a pas pu partir, le go est annulé ci-dessus : ni « on » ni salve.
        if decision.rejoin:
            self._voice_relaunch_step(now)   # premier « on » tout de suite, la suite au tick

    def _fresh_pose(self, now: float):
        """(x, y) si la pose a moins de RouteConfig.odom_timeout_ms, sinon None."""
        if self._pose is not None and (now - self._pose[2]) * 1000.0 <= RouteConfig.odom_timeout_ms:
            return self._pose[:2]
        return None

    def _fresh_pose_cap(self, now: float):
        """(x, y, cap_rad) sous la MÊME fraîcheur que _fresh_pose, sinon None (lot S2c) :
        « se tourner vers » calcule son angle, il ne le devine jamais sans cap frais."""
        if self._pose is not None and (now - self._pose[2]) * 1000.0 <= RouteConfig.odom_timeout_ms:
            return (self._pose[0], self._pose[1], self._pose[3])
        return None

    def _off_by_david(self) -> bool:
        return self.goto_policy.off_by_david(self.reenable.latched_state, self.reenable.cause,
                                             self.reenable.off_by_cmd)

    def _reply(self, intent: dict, effect: str, reason=None, name=None, **extra):
        """Réponse au geste (topics.REHEARSAL_CHAT_MOVE_REPLY), APRÈS le journal :
        une publication en échec ne doit ni taire le journal ni empêcher la
        manœuvre acceptée (le chat borne lui-même une réponse manquante)."""
        try:
            self.pub_reply.publish(StringTime(msg=move_reply(intent, effect, reason, name, **extra), time=0, anim=False))
        except Exception as e:   # noqa: BLE001 — jamais fatal (cf. docstring)
            self.get_logger().error(f"chat_move_reply : {e!r}")

    def _aller_voir(self, intent: dict):
        """« Aller voir » (lot M1 ; cible par `id` du tableau depuis O1 ; au bord de l'emprise depuis
        S4-f) : arbitré, journalisé `aller_voir`, puis exécuté — arrêt vocal levé, ordre sur route_goto."""
        now = time.monotonic()
        rang = rang_etape(intent)
        decision = decide_goto(intent, tableau=self._tableau_frais(now), pose=self._fresh_pose(now),
                               off_by_david=self._off_by_david(), emprises={p.name: p.emprise for p in self._pois}) \
            if rang is not False else GotoDecision("invalid")
        # Champs du CONTRAT seulement (le producteur est un LLM).
        payload = {k: intent[k] for k in ("objet", "id", ETAPE) if k in intent}
        payload["effect"] = decision.effect
        if decision.objet is not None:
            payload["name"] = decision.objet.nom
        if decision.distance is not None:
            payload["distance"] = round(decision.distance, 2)
        # Étape d'une approche par étapes (S4-d suite) : arrêt raccourci, jamais allongé ; couloir (S4-f B1).
        # Déjà là (S4-f C2, décidé par le sélecteur seul, demande marquée) : une arrivée à 0 m, sans couloir.
        ordre = derniere = reste = None
        mode = intent.get(CHAT_MOVE_DEJA_LA) if decision.effect == "accepted" else None
        if mode in CHAT_MOVE_DEJA_LA_MODES:
            ordre = ordre_deja_la(decision.objet, decision.distance, mode, self._fresh_pose_cap(now))
            derniere, payload[CHAT_MOVE_DEJA_LA] = (True if rang is not None else None), mode
        elif decision.effect == "accepted":
            standoff, derniere, reste = arret_aller_voir(decision.objet, decision.distance, self._fresh_pose(now),
                                                         self._garde_corps_m, rang, self._trace)
            # T166 : jugé jusqu'à l'arrêt FINAL, même pour une étape ; refusé avant de partir, aucun ordre.
            final = arret_aller_voir(decision.objet, decision.distance, self._fresh_pose(now), self._garde_corps_m,
                                     None, self._trace)[0]
            obstacle = objet_en_travers(self._fresh_pose(now), decision.objet, final, self._pois, self._flanc_corps_m)
            if obstacle is not None:
                self.log("aller_voir", {**payload, "effect": CHAT_MOVE_REPLY_OBSTACLE, **obstacle})
                self._reply(intent, CHAT_MOVE_REPLY_OBSTACLE, **obstacle)
                return
            ordre = goto_order(decision.objet, self._garde_corps_m, standoff)
            payload.update({"standoff": standoff, DERNIERE: derniere} if rang is not None else {})
            payload.update({} if reste is None else {BORD_DU_CHEMIN: reste})
        self.log("aller_voir", payload)
        extra = {} if reste is None else {BORD_DU_CHEMIN: round(reste, 1)}
        self._reply(intent, decision.effect, name=decision.objet.nom if decision.effect == "accepted" else None,
                    **extra, **({} if derniere is None else {DERNIERE: derniere}))
        if ordre is not None:
            self._accept_maneuver(decision.objet.nom, ordre, "aller_voir", now)

    def _geste(self, intent: dict):
        """Gestes chiffrés (lot M2) : « tourner » / « avancer », arbitrés,
        journalisés sous le nom de la commande, acceptés comme « aller voir »."""
        now = time.monotonic()
        kind = intent["cmd"]
        # T132 : « avancer » reste dans le couloir du tracé (il lui faut le cap et le tracé).
        decision = decide_turn(intent, pose_known=self._fresh_pose(now) is not None, off_by_david=self._off_by_david()) \
            if kind == CHAT_MOVE_TURN_CMD else \
            decide_forward(intent, pose=self._fresh_pose_cap(now), trace=self._trace, off_by_david=self._off_by_david())
        # Champs du CONTRAT seulement (le producteur est un LLM : le reste ne
        # va pas au journal).
        payload = {k: intent[k] for k in ("angle_deg", "sens", "metres") if k in intent}
        payload["effect"] = decision.effect
        if decision.reason is not None:
            payload["reason"] = decision.reason
        if decision.name is not None:
            payload["name"] = decision.name
        if decision.reste_m is not None:
            payload[BORD_DU_CHEMIN] = decision.reste_m
        self.log(kind, payload)
        reste = round(decision.reste_m or 0.0, 1)   # au dixième ; arrondi à 0 : non dit (relecture T132, M2)
        self._reply(intent, decision.effect, decision.reason, **({BORD_DU_CHEMIN: reste} if reste else {}),
                    name=decision.name if decision.effect == "accepted" else None)
        if decision.effect == "accepted":
            self._accept_maneuver(decision.name, decision.order, kind, now)

    def _tourner_vers(self, intent: dict):
        """« Se tourner vers <objet> » (lot S2c) : l'angle est CALCULÉ ici depuis la pose et la
        position de l'objet, jamais lu dans l'intention — le LLM nomme, il ne devine plus
        (séance du 25/11 : « regarde l'éléphant à droite » -> pivot fixe de −90°). Exécuté par
        le chemin EXISTANT de « tourner » : mêmes bornes, même corps sûr, même route_goto.

        Une manœuvre ORDINAIRE, acceptée exactement comme « tourner » (relecture adverse S2c,
        28/11) : elle lève l'arrêt vocal qu'un « tourner » lèverait, et rien d'autre. Elle n'a
        plus de régime « sur place » : retenu sous l'arrêt, le pivot ne tournait pas (facteur 0,
        `held` dans goto.py) puis partait au « go » suivant, et Didier restait planté. La lubie
        n'envoie donc plus « stop » puis « tourner_vers » : son arrêt EST ce pivot (didier_jeu,
        selecteur), qui finit `arrived`, à l'arrêt face à l'objet."""
        now = time.monotonic()
        decision = decide_turn_to(intent, tableau=self._tableau_frais(now), pose=self._fresh_pose_cap(now),
                                  off_by_david=self._off_by_david(), emprises={p.name: p.emprise for p in self._pois})
        # Champs du CONTRAT seulement (le producteur est un LLM).
        payload = {k: intent[k] for k in ("objet", "id") if k in intent}
        payload["effect"] = decision.effect
        if decision.angle_deg is not None:
            payload["angle_deg"] = decision.angle_deg
        if decision.objet is not None:
            payload["name"] = decision.objet.nom
        self.log(CHAT_MOVE_TURN_TO_CMD, payload)
        # `name` = nom de l'ORDRE parti (« pivot +45° »), comme les autres gestes : c'est lui
        # que route_goto_result renverra, et c'est sur lui que le chat apparie l'issue.
        self._reply(intent, decision.effect,
                    name=decision.name if decision.effect == "accepted" else None)
        if decision.effect == "accepted":
            # Origine « didier » = le pivot d'une LUBIE (sélecteur) : un « go » reçu pendant
            # lui est retenu, jamais perdu (GotoPolicy, GO DIFFÉRÉ).
            self._accept_maneuver(decision.name, decision.order, CHAT_MOVE_TURN_TO_CMD, now,
                                  pivot_lubie=intent.get("origine") == CHAT_MOVE_ORIGINE_DIDIER)

    def _tour_de(self, intent: dict):
        """« Faire le tour » (lot M3) : arbitré, journalisé `tour_de`, accepté
        comme « aller voir »."""
        now = time.monotonic()
        decision = decide_tour(intent, tableau=self._tableau_frais(now), tours=self._tours,
                               pose=self._fresh_pose(now),
                               off_by_david=self._off_by_david())
        # Champs du CONTRAT seulement (le producteur est un LLM).
        payload = {k: intent[k] for k in ("objet", "id", "sens") if k in intent}
        payload["effect"] = decision.effect
        if decision.reason is not None:
            payload["reason"] = decision.reason
        if decision.name is not None:
            payload["name"] = decision.name
        if decision.distance is not None:
            payload["distance"] = round(decision.distance, 2)
        self.log(CHAT_MOVE_TOUR_CMD, payload)
        self._reply(intent, decision.effect, decision.reason,
                    name=decision.name if decision.effect == "accepted" else None)
        if decision.effect == "accepted":
            self._accept_maneuver(decision.name, decision.order, CHAT_MOVE_TOUR_CMD, now)

    def _halte(self, intent: dict, origine):
        """Halte avant un bug joué (B5b, 26/12 ; règle : decisions_gestes.refus_halte). Acceptée, c'est une
        manœuvre ordinaire : la route est quittée, le « go » d'après rejoint (GotoPolicy)."""
        raison = refus_halte(origine, off_by_david=self._off_by_david(), arret_pose=self._arret_tenu(),
                             latched_state=self.reenable.latched_state, manoeuvre=self.goto_policy.owned)
        effet = "accepted" if raison is None else CHAT_MOVE_REPLY_HALTE_REFUSEE
        self.log(CHAT_MOVE_HALTE_CMD, {"effect": effet, "origine": origine, **({"reason": raison} if raison else {})})
        self._reply(intent, effet, raison, name=CHAT_MOVE_HALTE_CMD if raison is None else None)
        if raison is None:
            self._accept_maneuver(CHAT_MOVE_HALTE_CMD, json.dumps(ROUTE_GOTO_HALTE), CHAT_MOVE_HALTE_CMD,
                                  time.monotonic(), pivot_lubie=True)

    def _accept_maneuver(self, name: str, order: str, by: str, now: float, pivot_lubie: bool = False):
        """Manœuvre ACCEPTÉE (aller voir, tourner, avancer, tour, se tourner vers) : comme un
        « go » pour ce qui retient Didier, puis l'ordre part sur route_goto.
        `pivot_lubie` : cf. GotoPolicy.accept.
        L'ordre part D'ABORD : il suspend la route, et l'arrêt n'est levé qu'ensuite (route_arret en dernier,
        _publish_state). Ordre ou vitesse impossible à publier : l'arrêt reste posé."""
        self.pub_goto.publish(StringTime(msg=order, time=0, anim=False))
        self.goto_policy.accept(name, pivot_lubie=pivot_lubie)
        arret, relaunching = (self.voice.hold_before, self.voice.hold_origine), self.voice.relaunching
        voice = self.voice.accept_goto(speed_in_effect=self._voice_context())
        if relaunching:
            self.log("voice_relaunch_cancelled", {"by": by})
        # Relance après kill (retenue sous un arrêt, ou pas encore partie) : ANNULÉE comme la
        # salve (relecture du 28/11, B2) — son « route on », parti au tick suivant une fois
        # l'arrêt levé par l'acceptation, abandonnait la manœuvre et Didier partait sur la
        # route. La reprise après la manœuvre passe par le « go » (GotoPolicy).
        dropped = self.reenable.abort()
        if dropped:
            self.log("route_reenable_cancelled", {"after_kill": dropped, "by": by})
        if voice.speed is not None:
            try:
                self._publish(ROUTE_SPEED_TOPIC, json.dumps(voice.speed))
            except Exception:
                self.voice.annuler_levee(*arret, salve_avant=True)
                raise
            self.log("voice_hold_released", {"by": by, "speed": voice.speed})

    def _voice_relaunch_step(self, now: float):
        """Salve de relance vocale : envoie « on » quand c'est dû, journalise l'expiration."""
        # T123 : route_driver mort -> la salve attend sa renaissance (ni envoi, expiration
        # bornée à VOICE_RELAUNCH_ATTENTE_MAX_S) ; l'attente est dite UNE fois par salve.
        attend = self._route_driver_mort and self.voice.relaunching
        send, expired = self.voice.relaunch_due(now, held=self._arret_tenu(),
                                                corps_mort=self._route_driver_mort)
        if attend and not expired and not self._salve_attente_dite:
            self._salve_attente_dite = True
            self.log("voice_relaunch_waiting", {"reason": "route_driver_mort"})
        if not self.voice.relaunching:
            self._salve_attente_dite = False
        if send:
            self._envoyer_on("relance vocale")
        if expired:
            self.log("voice_relaunch_expired", {})

    def _abort(self, reason: str):
        """Tout révoquer, en une fois : pannes actives, relances armées,
        processus gelés (ceinture : le gardien détaché fera aussi SIGCONT)."""
        # Voix d'abord : salve de relance annulée ; l'arrêt vocal est GARDÉ (lot S1, M2 :
        # Didier reste arrêté, le « go » de David ou le fader le relance avec sa vitesse).
        relaunching = self.voice.fin_de_seance()
        if relaunching:
            self.log("voice_relaunch_cancelled", {"by": "abort"})
        # Toute manœuvre « aller voir » tombe aussi (Didier s'arrête) : cancel
        # TOUJOURS publié — un régisseur relancé ne sait pas s'il en a ordonné une.
        self.goto_policy.cancel("abort")
        try:
            self.pub_goto.publish(StringTime(msg=json.dumps(ROUTE_GOTO_CANCEL), time=0, anim=False))
        except Exception as e:   # l'abort doit aller au bout (pannes à révoquer)
            self.get_logger().error(f"route_goto cancel : {e!r}")
        # Relances vidées AVANT l'exécution : l'action « end » qui suit ne les retrouve pas.
        dropped = self.reenable.abort()
        self._execute(self.director.abort(time.monotonic()))
        for proc in list(self._paused):
            self._resume(proc)
        self.log("scenario_abort", {"cmd": reason, "reenable_dropped": dropped})
        self._publish_state()

    def _resume(self, proc: str):
        try:
            apply("resume", proc)
        except (ProcessFaultError, OSError) as e:
            self.get_logger().error(f"resume {proc} : {e}")
        self._paused.pop(proc, None)

    def _tick(self):
        now = time.monotonic()
        try:
            self._execute(self.director.tick(now))
        except Exception as e:   # un timer qui lève tue le node : jamais ici
            self.get_logger().error(f"tick : {e!r}")
        # Relance après kill : seulement quand route_driver est REVENU et ABONNÉ
        # à `route` (sinon le « on » partirait dans le vide, et le journal mentirait).
        ready = self.pub_route.get_subscription_count() > 0 and bool(find_pids("route_driver"))
        if self._arret_tenu():
            # Relance sous arrêt (relecture adverse du 28/11) : route_driver renaît à la vitesse
            # de son launch ; un « on » maintenant le ferait rouler sous l'arrêt (celui de David :
            # sans son GO). Rien ne part ni n'expire ; la relance part à la levée de l'arrêt.
            held = self.reenable.hold(now)
            if held:
                self.log("route_reenable_held", {"after_kill": held, "reason": "arret"})
            send, expired = False, []
        else:
            send, expired = self.reenable.due(now, ready)
        if send:
            self._envoyer_on(f"relance route {self.reenable.pending()}")   # chaque retry_s jusqu'à confirmation
        if expired:
            self.log("route_reenable_expired", {"after_kill": expired})
        try:
            self._voice_relaunch_step(now)
        except Exception as e:   # un timer qui lève tue le node : jamais ici
            self.get_logger().error(f"relance vocale : {e!r}")

    # --- exécution des actions ---------------------------------------------
    def _execute(self, actions):
        """Panne `speed` pendant un arrêt vocal : rien publié, journalisée
        `"suppressed_by": "voice_hold"`."""
        for a in actions:
            if a.kind == "end":
                # Fin de séance (durée, ou abort qui l'a déjà fait) : comme
                # _abort — salve annulée, arrêt vocal GARDÉ (M2).
                relaunching = self.voice.fin_de_seance()
                if relaunching:
                    self.log("voice_relaunch_cancelled", {"by": "fin"})
                # Le go retenu pendant un pivot de lubie tombe aussi (3e relecture, 28/11).
                differe = self.goto_policy.oublier_go_differe()
                if differe is not None:
                    self.log("go_differe_oublie", {"by": "fin", "origine": differe})
                # Une relance après kill (retenue sous un arrêt) ne survit pas à la séance : le
                # GO de David après la fin ne doit pas rallumer la route (relecture du 28/11).
                dropped = self.reenable.abort()
                if dropped:
                    self.log("route_reenable_cancelled", {"after_kill": dropped, "by": "fin"})
                self.log("scenario_end", {"status": self.director.status()})
                self._publish_state()
                continue
            f = a.fault
            payload = {"id": f.id, "type": f.type, "params": f.params}
            if a.kind == "skip":
                self.log("fault_skip", payload)
                continue
            if f.type == "speed" and self.voice.hold_before is not None:
                payload["suppressed_by"] = "voice_hold"   # cf. _apply, règle générale
            try:
                self._apply(a.kind, f)
                self.log(f"fault_{a.kind}", payload)
            except Exception as e:   # ProcessFaultError, RuntimeError, OSError (pgrep absent, PID…)
                self.log("fault_error", dict(payload, error=repr(e)))
                if a.kind == "start":
                    # Jamais de fault_stop pour une panne jamais appliquée.
                    self.director.cancel(f.id, time.monotonic())

    def _apply(self, kind: str, f):
        p = f.params
        if f.type == "relay":
            if kind == "start":
                until_ms = int(f.duration_s * 1000)
                cmd = {"relay": p["relay"], "op": p["op"],
                       "params": {k: v for k, v in p.items() if k not in ("relay", "op")},
                       "until_ms": until_ms}
            else:
                cmd = {"relay": p["relay"], "op": "pass", "params": {}, "until_ms": None}
            self.pub_relay.publish(StringTime(msg=json.dumps(cmd), time=0, anim=False))
        elif f.type == "pause":
            if kind == "start":
                # Gardien détaché : SIGCONT après la durée même si le régisseur meurt.
                pids = pause_bounded(p["process"], f.duration_s)
                if not pids:
                    raise RuntimeError(f"aucun processus « {p['process']} » à mettre en pause")
                self._paused[p["process"]] = pids
            else:
                self._resume(p["process"])
        elif f.type == "kill":
            if kind == "start":
                pids = apply("kill", p["process"])
                if not pids:
                    raise RuntimeError(f"aucun processus « {p['process']} » à tuer")
                if p["process"] == "route_driver":
                    # Mort jusqu'à sa cause latchée « boot » : les gestes sont refusés d'ici là.
                    self._route_driver_mort = True
                if p.get("reenable", True) and not self.reenable.arm(f.id, time.monotonic()):
                    self.log("route_reenable_skipped", {"after_kill": f.id, "reason": "route était OFF"})
        elif f.type == "speed":
            # Fin : la vitesse EN VIGUEUR (le fader de David), pas le restore figé.
            # Début : sa valeur, jamais plus que ce fader.
            value = (self._speed_in_effect(p["restore"]) if kind != "start" else
                     p["value"] if self._external_speed is None else min(p["value"], self._external_speed))
            # RÈGLE GÉNÉRALE (défaut vécu en sim le 22/10) : pendant un arrêt
            # vocal, AUCUNE vitesse non nulle du scénario — Didier reste
            # arrêté. La panne reste active logiquement : sa `value` compte
            # comme vitesse en vigueur pour le « go » (_voice_move).
            if self.voice.hold_before is None:
                self._publish(ROUTE_SPEED_TOPIC, json.dumps(value))
        elif f.type in MESSAGE_TYPES:
            # instruction / chat : messages calculés par la logique pure
            # (director.messages, gravée par test) — ici on publie, rien d'autre.
            for topic, payload in messages(f, kind):
                self._publish(topic, payload)

    def _publish_state(self) -> None:
        """Publie rehearsal/state (et route_arret, le verrou du pilote) SEULEMENT s'il a changé (pas de timer : appelé
        aux points où séance, arrêt vocal et curseur bougent -- start, fin, abort, voix,
        fader). Ne doit jamais faire échouer l'appelant (révocation, voix)."""
        try:
            arret = self.voice.hold_before is not None
            if arret != self._arret_dit:
                self.pub_arret.publish(StringTime(msg=json.dumps(arret), time=0, anim=False))
                self._arret_dit = arret
            payload = rehearsal_state(self.director.started, self.director.ended,
                                      arret, self._curseur == 0,
                                      self.voice.hold_origine not in (None, CHAT_MOVE_ORIGINE_DIDIER))
            if payload == self._last_state:
                return
            self.pub_state.publish(StringTime(msg=payload, time=0, anim=False))
            self._last_state = payload
        except Exception as e:
            self.get_logger().error(f"rehearsal/state : {e!r}")

    def _publish(self, topic: str, payload: str) -> None:
        """Publie sur le publisher de SON topic ; route_speed est noté dans
        _own_speed AVANT publication (son écho revient par notre abonnement)."""
        pubs = {INSTRUCTION_TOPIC: self.pub_instruction, ROUTE_SPEED_TOPIC: self.pub_speed,
                CHAT_FAULT_TOPIC: self.pub_chat_fault}
        if topic == ROUTE_SPEED_TOPIC:
            self._own_speed.append(payload)
        pubs[topic].publish(StringTime(msg=payload, time=0, anim=topic == ROUTE_SPEED_TOPIC))     # anim : pas David

    def _speed_in_effect(self, fallback: float) -> float:
        return speed_in_effect(self._external_speed, self._initial_speed, fallback)


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = DirectorNode()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    except Exception as e:
        logging.error(e, exc_info=True)
    finally:
        if node is not None:
            # Ctrl-C ou crash : on révoque tout avant de partir (ceinture ; le
            # gardien détaché et les chiens de garde des relais sont les bretelles).
            try:
                node._abort("shutdown")
            except Exception as e:
                logging.error(e, exc_info=True)
            node.destroy_node()
        # SIGTERM (kill du régisseur, arrêt du launch) a souvent DÉJÀ fermé le
        # contexte : un second shutdown lève et sort en code 1 (vécu 08/10).
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
