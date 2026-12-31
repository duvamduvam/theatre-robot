#!/usr/bin/env python3
"""Node `jeu_node` — le sélecteur de jeu de Didier (lot A1), I/O ROS SEULEMENT.

SIM-ONLY : refuse de démarrer hors ROS_DOMAIN_ID=43 (garde-fou de
didier_rehearsal, IMPORTÉ — son message dit « didier_rehearsal refuse de
démarrer », c'est connu et assumé : une seule définition du garde-fou).
Le refus a lieu AVANT rclpy.init : rien n'est jamais créé sur le domaine 42.

Lit   : vision/person_box (perception scriptée en A1), rehearsal/poi_event,
        rehearsal/chat_move (la BOUCHE, lue par l'ORIGINE de chaque demande, lot S1 :
        ordres de David exécutés tout de suite, « stop » toujours relayé),
        jeu/console (page scène), chat_transcript (parole entendue : remet à zéro
        le silence de la reprise), route (l'ordre de David : « off » coupe un bug et pose le
        verrou même si route_driver est mort, T195 et T261 ; « on » le lève si la route roule),
        chat_state (latché : pas de bug joué pendant qu'il parle ou réfléchit, lot I1b), route_state et route_state_cause (latchés),
        rehearsal/state (latché : la séance du régisseur ; hors séance ou état inconnu,
        aucune initiative de mouvement — règle R2 du lot S1 ; sous un arrêt de David, aucun
        bug joué, T194 et T207),
        route_goto_result, rehearsal/chat_move_reply (réponse du régisseur à un
        geste ; les nôtres y reviennent aussi, filtrées par `source`),
        animation_state (latché), scene/objets (latché, le tableau des objets du
        lot O1 : regard d'une lubie vers l'objet, cible d'un « va là », refus d'un
        geste de la bouche vers un objet hors d'atteinte — plus de pose ni de carte ici ;
        PÉRIMÉ par le sélecteur après theatre_contrats.objets.PEREMPTION_S sans republication),
        corps_sur/etat (latché, lot S2a : l'état du corps sûr, pour corps/etat et le refus
        « corps_sur » d'un ordre de David),
        ground_truth/odom (vitesse mesurée, lot B2a : aucun bug joué si Didier bouge ; rien d'autre),
        jeu/impro (volatile : le STOP IMPRO de David, didier_jeu.impro) et e_stop (l'arrêt d'urgence
        l'éteint sans attendre le corps sûr, qui peut être mort).
Écrit : jeu/chat_move (-> régisseur, qui y est abonné par défaut depuis L5-3 ; les ordres de David
        y portent l'heure où il les a dits, T207),
        rehearsal/chat_move_reply (-> chat_node : réponse à TOUTE demande de David — go,
        stop, pause, gestes —, lot S2a ; geste non transmis ou resté sans réponse, 15/11),
        animation (nom de séquence ; geste composé, theatre_contrats.geste_libre ; false : bug joué ou geste coupé), audio
        (« stop » seulement, derrière le « stop » dit par David, T175), look (« regarder », gaze_follower),
        jeu/intention (latché, republié toutes les 0,5 s), jeu/journal (+ JSONL),
        jeu/impro_state (latché, SEUL écrivain ; dit « off » dès le démarrage, mode dégradé compris ;
        republié au plus tard toutes les 2 s : muet, ses lecteurs la tiennent pour éteinte),
        jeu/repertoire (latché, lot L3, SEUL écrivain ; une fois, au démarrage : la palette du scénariste,
        json/palette-geste.json ; illisible ou mode dégradé : rien, donc aucun geste ne lui est offert),
        corps/etat (latché, lot S2a : l'état du corps, SEUL écrivain ; republié à chaque
        changement et au plus tard toutes les 2 s — Selecteur.rafraichir_corps, appelé avant
        chaque vidage ; rien en mode dégradé : ses lecteurs le tiennent alors pour inconnu).
Lot S1 (25/11) : plus d'abonnement à chat_situation ni à mission_state — les mots-clés
du metteur en scène sont supprimés (spec-S1 §2). Paramètre `graine` : semence du
générateur qui tire la durée de silence des reprises (-1 = tirée au démarrage),
journalisée dans la ligne `demarrage` pour rejouer une séance.

SÉCURITÉ : AUCUN éditeur de Twist ici (gravé par test_contrat_node.py). Les
roues ne bougent que par le régisseur, qui arbitre, puis route_driver.
Lancement : par launch/jeu.launch.py (respawn), qui inclut rehearsal.launch.py — jamais de
régisseur sans ce node, qui seul lui relaie la bouche (revue A1, bloquant 2 ; lot L5-3).
Répertoire ou réglages illisibles -> MODE DÉGRADÉ (relais.RelaisSeul) : relais
stop/go seul, journal `degrade`.
"""
import json
import math
import os
import random
import time

# Garde-fou AVANT tout import rclpy à effet : check_domain est pur.
from didier_rehearsal.contracts import (ODOM_TOPIC, ROUTE_CMD_TOPIC, ROUTE_GOTO_RESULT_TOPIC,
                                       ROUTE_STATE_CAUSE_TOPIC, ROUTE_STATE_TOPIC, check_domain)
from didier_rehearsal.director import route_cmd_kind
from theatre_contrats import objets as tableau_objets
from theatre_contrats import stringtime, topics, tour_spontane
from theatre_contrats.chat_move import dates

from didier_jeu.journal import Journal, marquer_sans_pourquoi
from didier_jeu.reglages import charger_reglages
from didier_jeu.repertoire import (ambigues, bugs_a_refaire, bugs_joues, candidates, charger_deplacements, fichiers_bugs,
                                    palette, par_emploi, references)
from didier_jeu.relais import RelaisSeul
from didier_jeu.selecteur import Selecteur

# « regarder » (lot M2) : littéral gravé avec gaze_follower_node.LOOK_TOPIC
# (test_contrat_node.py le relit dans le vrai fichier).
LOOK_TOPIC = "look"
# Ce que Didier a COMPRIS (chat_node, « Flow », docs/interfaces.md) : JSON
# {"role": "david"|"didier", "text", "t_ms"} ; rôle david = parole entendue.
# Littéral gravé avec CHAT_TRANSCRIPT_TOPIC de chat_node (test_contrat_node.py).
TRANSCRIPT_TOPIC = "chat_transcript"
# État de la bouche (chat_node, latché, brut) : listening | thinking | speaking | off (lot I1b) ;
# littéral gravé avec CHAT_STATE_TOPIC de chat_node (test_bug.py).
CHAT_STATE_TOPIC = "chat_state"
# Republication de l'intention latchée (porte T6 : jamais muette plus de 1 s).
# 0,5 s et pas 1 s : le tick (0,1 s) ferait des écarts de 1,0 à 1,1 s, plus le
# transport DDS — la porte se mesure côté abonné.
INTENTION_PERIODE_S = 0.5


def _share(*parts):
    from ament_index_python.packages import get_package_share_directory
    return os.path.join(get_package_share_directory("didier_jeu"), *parts)


def main(args=None):
    check_domain(os.environ)   # refus hors domaine 43, AVANT rclpy.init

    import rclpy
    from geometry_msgs.msg import PointStamped
    from nav_msgs.msg import Odometry
    from rclpy.node import Node
    from std_msgs.msg import Bool
    from theatre_interfaces.msg import StringTime
    from theatre_contrats import qos

    class JeuNode(Node):
        def __init__(self):
            super().__init__("jeu_node")
            self.declare_parameter("reglages_file", _share("config", "reglages.yaml"))
            self.declare_parameter("deplacements_file", _share("config", "deplacements.yaml"))
            self.declare_parameter("sequences_dir", "/home/ros2_ws/json/sequences")
            self.declare_parameter("journal_dir", "/home/ros2_ws/log/jeu")
            # Semence des tirages de reprise (lot S1) ; -1 = tirée ici, journalisée.
            self.declare_parameter("graine", -1)
            p = lambda n: self.get_parameter(n).value  # noqa: E731
            graine = int(p("graine"))
            if graine < 0:
                graine = random.SystemRandom().randrange(2 ** 31)
            self.journal = None
            self._erreur_avis = None   # dernière lecture des avis sur les bugs : dite une fois
            self._fichiers_bugs = None   # signature de bugs-joues/ à sa dernière lecture (_relire_bugs)
            self._compteur = {"sans_pourquoi": 0}   # lignes sans pourquoi (bugs), comptées
            try:
                self.journal = Journal(p("journal_dir"))
                self.get_logger().info(f"journal : {self.journal.chemin}")
            except OSError as e:   # sans journal, le jeu (et surtout le relais) vit quand même
                self.get_logger().error(f"journal impossible : {e!r}")
            tick_s = 0.1
            try:
                self.reglages = charger_reglages(p("reglages_file"))
                tick_s = self.reglages.get("tick_s")
                pools, sans_emploi, doublons = par_emploi(candidates(p("sequences_dir")),
                                                          self.reglages.get("emplois"))
                homonymes = ambigues(p("sequences_dir"))
                if homonymes:
                    self.get_logger().warning(f"séquences refusées, nom porté aussi par une séquence hors du jeu : {homonymes}")
                self.sel = Selecteur(self.reglages, pools, charger_deplacements(p("deplacements_file")),
                                     graine=graine)
                demarrage = {"pourquoi": "le sélecteur de jeu démarre (simulation seulement, domaine 43)",
                             "graine": graine,
                             "repertoire": {k: [s.nom for s in v] for k, v in pools.items()},
                             "sans_emploi": sans_emploi, "doublons_sans_emploi": doublons, "homonymes_refuses": homonymes,
                             "superviseur": self.reglages.get("superviseur.mode")}
            except Exception as e:  # noqa: BLE001 — répertoire, réglages, vocabulaire illisibles
                # MODE DÉGRADÉ (revue A1, bloquant 2) : le régisseur
                # n'écoute de la bouche que le « stop » de David (T190) ; sans ce relais, son « go » serait perdu.
                self.get_logger().error(f"MODE DÉGRADÉ, relais stop/go seul : {e!r}")
                self.sel = RelaisSeul(repr(e))
                self._relire_bugs()
                demarrage = None

            self.pub_move = self.create_publisher(StringTime, topics.JEU_CHAT_MOVE, 10)
            self.pub_reply = self.create_publisher(StringTime, topics.REHEARSAL_CHAT_MOVE_REPLY, 10)
            self.pub_anim = self.create_publisher(StringTime, topics.ANIMATION, 10)
            self.pub_audio = self.create_publisher(StringTime, topics.AUDIO, 10)
            self.pub_look = self.create_publisher(StringTime, LOOK_TOPIC, 10)
            self.pub_intention = self.create_publisher(StringTime, topics.JEU_INTENTION, qos.latched())
            self.pub_journal = self.create_publisher(StringTime, topics.JEU_JOURNAL, 10)
            # Consigne d'un bug joué (B5d) : le tour spontané de la bouche, partagé avec la réflexion.
            self.pub_prompt = self.create_publisher(StringTime, tour_spontane.TOPIC, 10)
            # État du corps (lot S2a) : LATCHÉ des deux côtés, profondeur 1 (qos.latched()).
            self.pub_corps = self.create_publisher(StringTime, topics.CORPS_ETAT, qos.latched())

            self.pub_impro = self.create_publisher(StringTime, topics.JEU_IMPRO_STATE, qos.latched())
            self.pub_palette = self.create_publisher(StringTime, topics.JEU_REPERTOIRE, qos.latched())

            if demarrage is not None:
                # Bugs joués (lots I0, I1b) : inventaire journalisé au démarrage, refus compris ;
                # le sélecteur joue les acceptés (didier_jeu.bug). À part : un défaut ici ne doit
                # jamais faire tomber le jeu en mode dégradé (il joue alors sans bugs).
                try:
                    fichiers = fichiers_bugs(p("sequences_dir"))   # avant la lecture
                    self.sel.bugs.surveilles |= fichiers.keys()
                    inventaire = bugs_joues(p("sequences_dir"))
                    self.sel.bugs.inventaire = inventaire.acceptes
                    self._fichiers_bugs = fichiers      # en dernier : une lecture ratée sera refaite
                    self.sel.bugs.a_refaire = self._bugs_a_refaire
                    demarrage["bugs_joues"] = [b.id for b in inventaire.acceptes]
                    demarrage["bugs_refuses"] = {chemin: list(erreurs) for chemin, erreurs in inventaire.refuses}
                except (OSError, ValueError) as e:
                    self.get_logger().error(f"inventaire des bugs joués illisible : {e!r}")
                self.sel.gestes.references = self._references
                try:
                    self.pub_palette.publish(StringTime(msg=palette(p("sequences_dir")), time=0, anim=False))
                except (OSError, ValueError) as e:
                    self.get_logger().error(f"palette du geste composé illisible, aucun geste offert : {e!r}")
                    demarrage["palette_illisible"] = repr(e)
                self._journaliser("demarrage", demarrage)

            self.create_subscription(PointStamped, topics.VISION_PERSON_BOX, self._on_box, 1)   # T307 : la dernière mesure seule
            self.create_subscription(StringTime, topics.REHEARSAL_POI_EVENT, self._json(self.sel.sur_poi_event), 10)
            self.create_subscription(StringTime, topics.REHEARSAL_CHAT_MOVE,
                                     self._json(self.sel.sur_chat_move_bouche, date=True), 10)
            self.create_subscription(StringTime, topics.JEU_CONSOLE, self._json(self.sel.sur_console, date=True), 10)
            # STOP IMPRO : payload BRUT, décodé par son contrat ; volatile, un vieux « on » ne rallume rien.
            self.create_subscription(StringTime, topics.JEU_IMPRO, self._json(self.sel.sur_impro, brut=True), 10)
            self.create_subscription(Bool, topics.E_STOP, self._on_e_stop, qos.volatile(10))
            # Proposition du régisseur (lot S4-d, T111) : le payload BRUT, décodé par le contrat
            # (theatre_contrats.impro.decoder_proposition) ; « s_arreter », et « jouer » un geste composé (L2b).
            self.create_subscription(StringTime, topics.JEU_PROPOSITION,
                                     self._json(self.sel.sur_proposition, brut=True), 10)
            self.create_subscription(StringTime, TRANSCRIPT_TOPIC, self._on_transcript, 10)
            # LATCHÉ des deux côtés (chat_node publie TRANSIENT_LOCAL) : aucun bug joué sur la parole.
            self.create_subscription(StringTime, CHAT_STATE_TOPIC, self._json(self.sel.sur_chat_state), qos.latched())
            self.create_subscription(StringTime, ROUTE_STATE_TOPIC, self._on_route_state, qos.latched())
            self.create_subscription(StringTime, topics.FOLLOW_STATE, self._on_follow_state, qos.latched())
            self.create_subscription(StringTime, ROUTE_CMD_TOPIC, self._on_route_cmd, 10)
            # Cause latchée de l'état de route : « cmd » = Route OFF par David.
            self.create_subscription(StringTime, ROUTE_STATE_CAUSE_TOPIC, self._json(self.sel.sur_route_cause, date=True),
                                     qos.latched())
            self.create_subscription(StringTime, ROUTE_GOTO_RESULT_TOPIC, self._json(self.sel.sur_goto_result), 10)
            # Séance du régisseur (R2) : LATCHÉ des deux côtés (il publie TRANSIENT_LOCAL depth 1).
            self.create_subscription(StringTime, topics.REHEARSAL_STATE, self._json(self.sel.sur_seance),
                                     qos.latched())
            self.create_subscription(StringTime, topics.REHEARSAL_CHAT_MOVE_REPLY, self._json(self.sel.sur_move_reply), 10)
            self.create_subscription(StringTime, topics.ANIMATION_STATE, self._on_animation_state, qos.latched())
            self.create_subscription(StringTime, topics.SCENE_OBJETS, self._on_scene_objets, qos.latched())
            # Corps sûr (lot S2a) : LATCHÉ des deux côtés (corps_sur publie TRANSIENT_LOCAL depth 1).
            self.create_subscription(StringTime, topics.CORPS_SUR_ETAT, self._json(self.sel.sur_corps_sur),
                                     qos.latched())
            self.create_subscription(Odometry, ODOM_TOPIC, self._on_odom, 1)   # T307 : la dernière mesure seule
            self._t_intention = 0.0
            self.create_timer(tick_s, self._tick)
            self._vider()

        def _relire_bugs(self):
            """Fichier de bugs-joues/ ajouté ou modifié depuis le démarrage (T196) : inventaire relu, sinon le bug
            jouerait sans surveillance, ou sur son ancienne durée. À chaque changement de séquence, jamais au tick ;
            rien n'est lu si aucun fichier n'a changé. Effacé ou refusé, un bug n'est plus proposé mais reste
            surveillé : animations_node en joue encore la version qu'il a en mémoire."""
            dossier = self.get_parameter("sequences_dir").value
            try:
                fichiers = fichiers_bugs(dossier)
                if fichiers == self._fichiers_bugs:
                    return
                if isinstance(self.sel, RelaisSeul):
                    self.sel.bugs_connus |= fichiers.keys()
                else:
                    bugs = self.sel.bugs
                    bugs.surveilles |= fichiers.keys()
                    bugs.inventaire = bugs_joues(dossier).acceptes
                self._fichiers_bugs = fichiers
            except Exception as e:  # noqa: BLE001 — un callback qui lève tuerait le node ; l'inventaire connu reste
                self.get_logger().error(f"bugs joués relus : {e!r}")

        def _on_animation_state(self, msg):
            self._relire_bugs()      # avant : un bug inconnu qui paraît doit être surveillé dès son début
            self._json(self.sel.sur_animation_state)(msg)

        def _bugs_a_refaire(self):
            """Bugs marqués « à refaire » par David (B2 bis), lus au registre à chaque choix : pris en
            compte sans redémarrer. Illisible = None (aucun bug seul), dit une fois au journal."""
            erreur, ids = None, None
            try:
                ids = bugs_a_refaire(self.get_parameter("sequences_dir").value,
                                     [b.id for b in self.sel.bugs.inventaire])
            except (OSError, ValueError) as e:
                erreur = str(e)
            if erreur is not None and erreur != self._erreur_avis:
                self._journaliser("refus", {"pourquoi": f"avis de David sur les bugs illisibles : aucun bug joué seul ({erreur})"})
            self._erreur_avis = erreur
            return ids

        def _references(self):
            """Références du geste composé (L2b), relues à chaque geste comme le fait animations_node ; None = illisibles."""
            try:
                return references(self.get_parameter("sequences_dir").value)
            except (OSError, ValueError) as e:
                self.get_logger().error(f"données du robot illisibles, tout geste composé est refusé : {e!r}")
                return None

        # --- entrées ------------------------------------------------------
        def _json(self, handler, brut=False, date=False):
            """Callback StringTime -> handler(valeur JSON ou brute, now) ; `brut` : le texte
            du message tel quel (le handler décode par son contrat) ; `date` : ses heures en
            plus (chat_move.Dates, T207 ; rclpy ne donne `info` qu'à un callback à deux arguments). Un callback qui lève
            tuerait le node : jamais ici."""
            def cb(msg, **heure):
                try:
                    valeur = msg.msg if brut else stringtime.decode_or_raw(msg.msg.strip())
                    handler(valeur, time.monotonic(), **heure)
                except Exception as e:  # noqa: BLE001
                    self.get_logger().error(f"{handler.__name__} {msg.msg!r} : {e!r}")
                self._vider()
            return (lambda msg, info: cb(msg, dates=dates(info))) if date else cb

        def _on_box(self, msg):
            p = msg.point
            try:
                if all(math.isfinite(v) for v in (p.x, p.y, p.z)):
                    self.sel.sur_person_box(p.x, p.y, p.z, time.monotonic())
            except Exception as e:  # noqa: BLE001
                self.get_logger().error(f"person_box : {e!r}")
            self._vider()

        def _on_transcript(self, msg):
            v = stringtime.decode_or_raw(msg.msg)
            if isinstance(v, dict) and v.get("role") == "david":
                self.sel.sur_parole(v.get("text", ""), time.monotonic())
                self._vider()

        def _on_route_state(self, msg):
            # Contrat route_driver : payload BRUT (on/off/goto/arrived), JSON toléré.
            v = stringtime.decode_or_raw(msg.msg.strip())
            self.sel.sur_route_state(v if isinstance(v, str) else msg.msg.strip(), time.monotonic())

        def _on_follow_state(self, msg):
            suivi = getattr(self.sel, "suivi", None)   # absent en mode dégradé
            if suivi is not None:
                suivi.recevoir(msg.msg, time.monotonic())

        def _on_route_cmd(self, msg):
            # Même lecture que route_driver et le régisseur (off, false, 0 ; on, true, 1) ; restart : rien.
            ordre = route_cmd_kind(msg.msg)
            if ordre is not None:
                (self.sel.sur_route_off if ordre == "off" else self.sel.sur_route_on)(time.monotonic())
                self._vider()

        def _on_odom(self, msg):
            bugs = getattr(self.sel, "bugs", None)   # absent en mode dégradé
            if bugs is not None:
                v = msg.twist.twist
                bugs.mesurer(math.hypot(v.linear.x, v.linear.y), v.angular.z, time.monotonic(), v.linear.x)

        def _on_e_stop(self, msg):
            self.sel.sur_e_stop(bool(msg.data), time.monotonic())
            self._vider()

        def _on_scene_objets(self, msg):
            """Tableau des objets : illisible -> warning, le précédent est gardé ; mode
            dégradé (RelaisSeul) : rien à en faire."""
            try:
                tableau = tableau_objets.decoder(msg.msg)
            except ValueError as e:
                self.get_logger().warning(f"{topics.SCENE_OBJETS} refusé : {e}")
                return
            alerte = tableau_objets.avertissement(tableau)
            if alerte:
                self.get_logger().warning(f"{topics.SCENE_OBJETS} : {alerte}")
            sur_tableau = getattr(self.sel, "sur_tableau", None)
            if sur_tableau is not None:
                # Horodaté : le sélecteur le PÉRIME après tableau_objets.PEREMPTION_S (revue O1).
                sur_tableau(tableau, time.monotonic())
                self._vider()

        # --- tick et sorties ----------------------------------------------
        def _tick(self):
            now = time.monotonic()
            try:
                self.sel.tick(now)
            except Exception as e:  # noqa: BLE001
                self.get_logger().error(f"tick : {e!r}")
            if now - self._t_intention >= INTENTION_PERIODE_S:
                self.sel.sorties.append(("intention", self.sel.intention(now)))
            self._vider()

        def _vider(self):
            # État du corps (lot S2a) : recalculé avant CHAQUE vidage, pour partir dans le même lot
            # que ce qui l'a changé (après un stop : derrière lui). Absent en mode dégradé, comme le
            # battement de l'impro : ses lecteurs la tiennent alors pour éteinte.
            rafraichir = getattr(self.sel, "rafraichir_corps", None)
            if rafraichir is not None:
                try:
                    rafraichir(time.monotonic())
                    self.sel.impro.rafraichir(time.monotonic())
                except Exception as e:  # noqa: BLE001 — l'état du corps ne fait jamais tomber le relais
                    self.get_logger().error(f"corps/etat : {e!r}")
            for sortie in self.sel.vider_sorties():
                kind = sortie[0]
                if kind == "chat_move":
                    self.pub_move.publish(StringTime(msg=json.dumps(sortie[1]), time=0, anim=False))
                elif kind == "chat_move_reply":
                    self.pub_reply.publish(StringTime(msg=json.dumps(sortie[1], ensure_ascii=False),
                                                      time=0, anim=False))
                elif kind == "animation":
                    self.pub_anim.publish(StringTime(msg=json.dumps(sortie[1]), time=0, anim=False))
                elif kind == "audio":
                    self.pub_audio.publish(StringTime(msg=json.dumps(sortie[1]), time=0, anim=False))
                elif kind == "consigne_bug":
                    self.pub_prompt.publish(StringTime(msg=tour_spontane.encoder(
                        sortie[1], raison="bug joué", bug=sortie[2], due=sortie[3]), time=0, anim=False))
                elif kind == "look":
                    self.pub_look.publish(StringTime(msg=json.dumps(sortie[1]), time=0, anim=False))
                elif kind == "intention":
                    self._t_intention = time.monotonic()
                    self.pub_intention.publish(StringTime(msg=json.dumps(sortie[1], ensure_ascii=False),
                                                          time=0, anim=False))
                elif kind == "corps_etat":
                    self.pub_corps.publish(StringTime(msg=sortie[1], time=0, anim=False))
                elif kind == "impro_state":
                    self.pub_impro.publish(StringTime(msg=sortie[1], time=0, anim=False))
                elif kind == "journal":
                    self._journaliser(sortie[1], sortie[2])

        def _journaliser(self, type_, payload):
            payload = marquer_sans_pourquoi(payload, self._compteur)
            if self.journal is None:
                self.get_logger().info(f"{type_} {str(payload.get('pourquoi', ''))[:120]}")
                return
            try:
                ligne = self.journal.ecrire(int(time.monotonic() * 1000), type_, payload)
            except (OSError, ValueError) as e:
                # Disque plein : le journal est perdu, PAS le jeu.
                self.get_logger().error(f"journal : {e!r}")
                return
            self.get_logger().info(f"{type_} {payload.get('pourquoi', '')[:120]}")
            self.pub_journal.publish(StringTime(msg=ligne, time=0, anim=False))

    rclpy.init(args=args)
    node = JeuNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node.journal is not None:
            node.journal.fermer()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
