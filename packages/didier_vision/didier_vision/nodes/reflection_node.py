#!/usr/bin/env python3
"""Node 'reflection' : le metteur en scène intérieur de Didier (boucle 2).

QUOI : node FIN (I/O seulement). Écoute la conversation, la caméra, la
       perception, la route et les consignes ; décide (ReflectionScheduler)
       quand interroger un LLM AVEC réflexion ; en tire un tableau de
       situation (SITUATION_TOPIC, relu par chat_node à chaque réplique), un
       état de mission latché et, parfois, un tour de parole spontané
       (PROMPT_TOPIC). Toute la logique vit dans didier_vision/ai/{mission,
       situation,reflection,reflection_policy}.py (testée sans ROS).
POURQUOI un node SÉPARÉ de chat_node (cf. dadou_robot_ros/docs/etude-niveaux-
       reflexion.md) : la parole (< 1 s au premier mot) ne doit JAMAIS
       attendre la réflexion (3-7 s) ; les deux ne se parlent que par des
       topics asynchrones (didier_vision/ai/reflection_contract.py).
SÉCURITÉ : ce node ne publie JAMAIS sur cmd_vel* ni sur un topic de
       mouvement. Sa seule sortie vers le corps est une PROPOSITION sur
       jeu/proposition, que le sélecteur (seul décideur du corps) accepte ou
       refuse : « s_arreter » (T111), un arrêt ; « jouer » (lot L3), un geste
       composé qu'il ramène à ses bornes ; « aller_voir » (lot L4c), un NOM, jamais une distance
       ni un angle : le régisseur calcule le trajet et garde ses bornes. Réflexion morte = Didier parle moins
       bien (le tableau expire côté parole en SITUATION_TTL_S), rien de plus.
THREADS : les appels LLM tournent dans UN thread de travail unique, jamais
       dans un callback rclpy (ils bloqueraient les abonnements 5-7 s). L'état
       partagé (tableau, mission, ordonnanceur, transcript) est protégé par
       self._lock ; aucun appel réseau ni publication ne s'exécute sous verrou.
       Lot S4-g : le vérificateur de répliques a SON thread (un seul, jamais derrière une
       réflexion de 5-7 s : un démenti passé 6 s ne sert plus à la bouche).
GESTE COMPOSÉ (lot L3, spec I3 R2 quater) : le jeu n'est offert au LLM que palette reçue (jeu/repertoire), impro
       allumée, sur sa route ou route quittée (jamais en manœuvre) et corps libre de jouer
       (SituationBoard.peut_jouer), aucun geste en attente ni
       refus récent. Le geste d'abord, la parole ensuite : la direction part à la bouche quand `corps/etat.jeu` dit ce geste-là FINI (reflection_policy.AttenteJeu).
       Sa parole se décide à ce moment-là (_direction_a_servir), jamais au départ. D'ici là, une
       réflexion ordinaire ne donne que la situation et la mission.
TRAJET PROPOSÉ (lot L4c, spec I3 R3 quinquies) : « aller_voir » n'est offert qu'avec le jeu, et s'il y a un objet où
       aller (reflection.cibles_aller_voir). Même attente ; la direction part quand `corps/etat.geste` dit ce trajet-là ARRIVÉ, devant.
STOP IMPRO (lot L1) : `jeu/impro_state` éteint, illisible, jamais reçu ou muet depuis
       impro.PEREMPTION_S = ni tour spontané, ni proposition, ni battement de fond. Le tableau de situation continue, et la réponse à une
       demande de Didier (profonde) est toujours servie.
VÉRIFICATEUR (lot S4-g, docs/spec-S4-g-rattrapage.md) : chaque ligne « didier » de chat_transcript,
       quand `corps/etat` dit l'état du corps (T120 : geste récent ou non), est comparée à ce corps par un appel court (Sonnet,
       didier_vision.ai.verificateur). Faux : la ligne est marquée « (FAUX : … ) » dans la
       transcription donnée au metteur en scène, et un démenti part sur chat_dementi (la bouche se
       rattrape). Jamais de démenti sur une ligne de rattrapage (champ `rattrapage` de la ligne).
"""
import collections
import json
import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import rclpy
from geometry_msgs.msg import PointStamped
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from theatre_interfaces.msg import StringTime
from theatre_contrats import objets as tableau_objets
from theatre_contrats import corps_etat, dementi as contrat_dementi, impro, qos, topics
from sensor_msgs.msg import CompressedImage

from didier_vision.ai import llm_providers, personas, reflection, reflection_contract as contract, verificateur
from didier_vision.ai.mission import MissionState
from didier_vision.ai.reflection_policy import (AttenteJeu, DeepRequests, Flights, MemoireDirections,
                                                ReflectionScheduler, SpontaneousPolicy)
from didier_vision.ai.situation import (SituationBoard, decode_poi_event, decode_speed,
                                 decode_transcript_extras, decode_transcript_line, marquer_faux,
                                 persona_changed)
from didier_vision.ai.stage import decode_text_payload
from didier_vision.tracking.camera_source import (
    SOURCE_WEBCAM, camera_is_partner_effective, decode_camera_source)
from didier_vision.vision_config import (anthropic_key_present, camera_is_partner_from_env,
                                         chat_env_overrides, config)

# Topics consommés. Les noms `chat_*`, `rehearsal/poi_event`, `route_state`,
# `route_speed`, `/vision/person_box` et la vidéo sont des CONTRATS d'autres
# nodes (chat_node, régisseur, route_driver, person_tracker) : ne pas les
# renommer ici.
TRANSCRIPT_TOPIC = "chat_transcript"
POI_EVENT_TOPIC = "rehearsal/poi_event"
ROUTE_STATE_TOPIC = "route_state"
# Facteur de vitesse 0..1 (json.dumps(float)), publié en VOLATILE par le
# régisseur (dadou_robot_ros didier_rehearsal) : un node démarré après la
# dernière consigne ne connaît pas la vitesse — inconnue = considéré à
# l'arrêt (cf. SituationBoard.moving).
ROUTE_SPEED_TOPIC = "route_speed"
# COMMANDE de route (dadou_robot_ros didier_rehearsal, ROUTE_CMD_TOPIC) : lue
# SEULEMENT, pour son "restart" (nouvelle traversée) qui remet à neuf la
# mémoire des objets commentés en marche. Ce node n'y publie JAMAIS.
ROUTE_CMD_TOPIC = "route"
PERSON_BOX_TOPIC = topics.VISION_PERSON_BOX   # relatif depuis le lot L1a
INSTRUCTION_TOPIC = "chat_instruction"
CHAT_STATE_TOPIC = "chat_state"
# État du corps (écrit par le sélecteur, latché des DEUX côtés) : la même source que la bouche.
CORPS_ETAT_TOPIC = topics.CORPS_ETAT
# Personnalité ACTIVE de Didier, publiée par chat_node en TRANSIENT_LOCAL (msg
# brut) : l'abonnement DOIT être latché lui aussi, sinon rien n'arrive.
PERSONA_STATE_TOPIC = "persona_state"
# Source d'images de la perception (person_tracker, TRANSIENT_LOCAL) : la caméra
# Gazebo ne filme pas le partenaire devant l'écran.
CAMERA_SOURCE_STATE_TOPIC = "camera_source_state"

TICK_PERIOD_S = 0.5
TRANSCRIPT_KEEP = 30
PERSON_REAPPEAR_S = 5.0     # absence minimale pour parler de « réapparition »

LATCHED = qos.latched()
# Péremption du tableau des objets : LA valeur du contrat (objets_node republie à 1 Hz ; même
# borne chez la bouche, le sélecteur et la régie — revue O1, 19/11).
TABLEAU_TTL_S = tableau_objets.PEREMPTION_S


class ReflectionStartupError(RuntimeError):
    """Démarrage impossible (déjà loggé) ; main() sort proprement, code 1."""


class ReflectionNode(Node):
    def __init__(self):
        super().__init__("reflection")

        # Même lecture que chat_node : le partenaire vient de CHAT_PARTENAIRE
        # via chat_env_overrides (valeur invalide = échec explicite).
        try:
            overrides, _ = chat_env_overrides()
        except ValueError as exc:
            self.get_logger().error(f"Variable d'environnement invalide : {exc}")
            raise ReflectionStartupError("variable d'environnement invalide") from exc
        config.update(overrides)

        self.declare_parameter("destination", config["reflection_destination"])
        # Un paramètre ROS ne peut pas valoir None : "" = pas de partenaire connu.
        self.declare_parameter("partner", config["chat_partner"] or "")
        self._destination = self.get_parameter("destination").value
        self._partner = self.get_parameter("partner").value or None
        # Calculé UNE fois : la sim (domaine 43) filme le partenaire, pas un passant.
        self._camera_is_partner = camera_is_partner_from_env(os.environ, self._partner)
        # Source courante : « webcam » tant que rien n'est reçu (défaut du tracker).
        self._camera_source = SOURCE_WEBCAM

        self._lock = threading.Lock()
        self._board = SituationBoard()
        self._mission = MissionState(self._destination)
        self._scheduler = ReflectionScheduler()
        self._policy = SpontaneousPolicy()
        self._directions = MemoireDirections()   # lot S4-d : numéros, fermeture, objets commentés
        self._transcript = collections.deque(maxlen=TRANSCRIPT_KEEP)
        self._instruction = None
        self._deep = DeepRequests()    # demande "reflechir" + son nouvel essai unique
        self._persona = None           # inconnue tant que persona_state n'est pas reçu
        self._chat_state = ""          # inconnu tant que chat_node n'a rien publié
        self._image = None             # (octets JPEG, heure d'arrivée)
        self._tableau = None           # (tableau des objets, heure d'arrivée) — lot O1
        self._trace_objets = reflection.TraceObjets()      # T155 : la ligne envoyée, tracée si elle change
        self._last_person_s = None
        self._last_transcript_s = None
        self._last_spontaneous_s = None
        self._pending_pois = []        # objets ENTRÉS depuis le dernier job, dans l'ordre
        # Au plus un ordinaire + un profond en vol (cf. reflection_policy.Flights).
        self._flights = Flights()
        self._last_published = None    # (texte, heure) du dernier tableau publié
        self._corps = None             # (phrase de corps/etat, heure de réception) — lot S4-g
        self._palette = None           # noms qu'un geste peut porter (jeu/repertoire) ; None = aucun geste offert
        self._attente = AttenteJeu(int(time.time()))
        self._impro = None             # STOP IMPRO : heure du dernier « on » du sélecteur ; None = éteinte

        # Fournisseur (16/11) : même réglage que la bouche (chat_llm_provider,
        # CHAT_LLM_FOURNISSEUR) ; anthropic demandé sans clé = échec explicite.
        try:
            provider = llm_providers.resolve_provider(
                config["chat_llm_provider"], config["reflection_model"], anthropic_key_present())
        except llm_providers.ProviderConfigError as exc:
            self.get_logger().error(f"Fournisseur LLM : {exc}")
            raise ReflectionStartupError("fournisseur LLM impossible") from exc
        self._reflector = reflection.Reflector(
            model=config["reflection_model"], base_url=config["chat_llm_base_url"],
            extra_body=config["reflection_extra_body"],
            max_tokens=config["reflection_max_tokens"], provider=provider)
        # 2 fils : une demande profonde part pendant un ordinaire en vol (01/11).
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="reflection")
        # Lot S4-g : le vérificateur de répliques, à part (cf. THREADS).
        self._executor_verificateur = ThreadPoolExecutor(max_workers=1, thread_name_prefix="verificateur")

        self._situation_pub = self.create_publisher(StringTime, contract.SITUATION_TOPIC, 10)
        self._prompt_pub = self.create_publisher(StringTime, contract.PROMPT_TOPIC, 10)
        self._mission_pub = self.create_publisher(StringTime, contract.MISSION_STATE_TOPIC, LATCHED)
        # « s_arreter » (T111) et « jouer » (L3), proposées au sélecteur (volatile, contrat impro).
        self._proposition_pub = self.create_publisher(StringTime, topics.JEU_PROPOSITION, 10)
        # Lot S4-g : « ce que Didier vient de dire est faux » (volatile, contrat theatre_contrats.dementi).
        self._dementi_pub = self.create_publisher(StringTime, contrat_dementi.TOPIC, 10)

        self.create_subscription(StringTime, TRANSCRIPT_TOPIC, self._on_transcript, 10)
        self.create_subscription(StringTime, POI_EVENT_TOPIC, self._on_poi_event, 10)
        self.create_subscription(StringTime, ROUTE_STATE_TOPIC, self._on_route_state, LATCHED)
        self.create_subscription(StringTime, ROUTE_SPEED_TOPIC, self._on_route_speed, 10)
        self.create_subscription(StringTime, ROUTE_CMD_TOPIC, self._on_route_cmd, 10)
        self.create_subscription(PointStamped, PERSON_BOX_TOPIC, self._on_person_box, 10)
        # BEST_EFFORT : compatible avec un éditeur fiable ou non, et une trame
        # perdue n'a aucune importance (on ne garde que la dernière).
        self.create_subscription(
            CompressedImage, contract.VIDEO_TOPIC, self._on_image,
            QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))
        self.create_subscription(StringTime, INSTRUCTION_TOPIC, self._on_instruction, 10)
        self.create_subscription(StringTime, CHAT_STATE_TOPIC, self._on_chat_state, LATCHED)
        self.create_subscription(StringTime, PERSONA_STATE_TOPIC, self._on_persona_state, LATCHED)
        self.create_subscription(
            StringTime, CAMERA_SOURCE_STATE_TOPIC, self._on_camera_source_state, LATCHED)
        self.create_subscription(StringTime, contract.REFLECT_TOPIC, self._on_reflect, 10)
        # Tableau des objets (lot O1) : les MÊMES noms que la bouche ; LATCHÉ des deux côtés.
        self.create_subscription(StringTime, topics.SCENE_OBJETS, self._on_scene_objets, LATCHED)
        # État du corps (lot S4-g) : la porte du vérificateur ; latché des deux côtés comme la bouche.
        self.create_subscription(StringTime, CORPS_ETAT_TOPIC, self._on_corps_etat, LATCHED)
        self.create_subscription(StringTime, topics.JEU_IMPRO_STATE, self._on_impro_state, LATCHED)
        self.create_subscription(StringTime, topics.JEU_REPERTOIRE, self._on_palette, LATCHED)

        self._publish_mission()
        self.create_timer(TICK_PERIOD_S, self._tick)
        self.get_logger().info(
            f"reflection prêt : destination={self._destination!r}, partenaire={self._partner!r}, "
            f"caméra=partenaire:{self._camera_is_partner}, "
            f"modèle={config['reflection_model']}, fournisseur={provider}"
            f"{' (secours OpenRouter)' if provider == llm_providers.PROVIDER_ANTHROPIC else ''}, "
            f"images={config['reflection_use_image']}")

    # -- abonnements (rapides : aucun appel réseau) ---------------------------

    def _on_scene_objets(self, msg):
        """Tableau des objets : illisible -> warning (le précédent est gardé)."""
        try:
            tableau = tableau_objets.decoder(msg.msg)
        except ValueError as exc:
            self.get_logger().warning(f"{topics.SCENE_OBJETS} refusé : {exc}")
            return
        alerte = tableau_objets.avertissement(tableau)
        if alerte:
            self.get_logger().warning(f"{topics.SCENE_OBJETS} : {alerte}")
        with self._lock:
            self._tableau = (tableau, time.monotonic())

    def _tableau_frais(self, now):
        """Le tableau des objets, None s'il est périmé (objets_node republie à 1 Hz) ; appelé verrou pris."""
        return self._tableau[0] if self._tableau is not None and now - self._tableau[1] <= TABLEAU_TTL_S else None

    def _roule(self, now):
        """Arrêté par le corps sûr, il peut parler (T285) ; mais les roues repartent dès que la voie est libre, même pendant
        sa phrase : seulement là où un « stop » crié les arrête (mouvement à la voix), comme pour parler en roulant."""
        return self._board.moving(now, retenu_compte=config["chat_move_enabled"])

    def _direction_a_servir(self, geste, jeu, now):
        """Le geste fini peut-il parler (appelé verrou pris) ? Pas s'il a été amputé : elle parlerait de ce qu'il n'a pas
        fait. À l'arrêt oui, même parti en roulant ; en marche, seulement de l'objet croisé au départ. Un trajet arrivé
        suit la même règle."""
        return bool(geste.direction) and (geste.trajet or not jeu.ampute) and impro.encore_allumee(self._impro, now) \
            and not self._policy.muet_en_marche(self._roule(now), geste.croise, self._board.personne_en_vue(now))

    def _on_corps_etat(self, msg):
        """Phrase de `corps/etat`, avec l'heure de réception locale (sa péremption se compte ici,
        comme côté bouche). `decoder` ne lève jamais : un état illisible rend INCONNU, qui ferme la
        porte du vérificateur. Porte aussi la réponse au geste ou au trajet proposé : fini, sa direction est servie."""
        etat = corps_etat.decoder(msg.msg)
        now = time.monotonic()
        texte = None
        with self._lock:
            self._corps = (etat.phrase, now)
            self._board.set_corps(etat, now)
            fini = self._attente.recevoir(etat.jeu, now) or self._attente.recevoir_trajet(etat.geste, now)
            if fini is not None and self._direction_a_servir(fini, etat.jeu, now):
                numero, _ = self._directions.ouvrir(fini.direction, fini.objet.nom if fini.objet else None)
                if numero is not None:      # sinon : même texte qu'une direction déjà donnée, rien à dire
                    self._board.set_reflection(None, fini.direction, now)
                    self._directions.servie(numero)
                    self._last_spontaneous_s = now
                    if fini.croise is not None:
                        self._policy.remarquer(fini.croise)
                    if fini.trajet:     # l'objet RELU : au départ, il était à 6 m
                        texte = reflection.direction_pour_bouche(fini.direction, reflection.objet_du_tableau(
                            self._tableau_frais(now), fini.objet.nom if fini.objet else None))
                    else:
                        texte = reflection.direction_du_geste(fini.direction, fini.objet, etat.jeu.desc)
        if texte is not None:
            self._prompt_pub.publish(StringTime(msg=contract.encode_prompt(texte, fini.raison), time=0, anim=False))
        if fini is not None:
            quoi = f"trajet n°{fini.n} arrivé" if fini.trajet else f"geste n°{fini.n} joué ({etat.jeu.desc})"
            self.get_logger().info(f"{quoi} : direction servie={texte is not None}")

    def _on_palette(self, msg):
        palette = impro.decoder_palette(msg.msg)
        if palette is None:
            self.get_logger().warning(f"{topics.JEU_REPERTOIRE} illisible, aucun geste offert : {msg.msg!r:.200}")
        with self._lock:
            self._palette = palette

    def _on_impro_state(self, msg):
        """Un état illisible se lit « éteinte » : dans le doute, Didier ne prend pas d'initiative."""
        etat = impro.decoder_etat(msg.msg)
        if etat is None:
            self.get_logger().warning(f"{topics.JEU_IMPRO_STATE} illisible : {msg.msg!r:.200}")
        now = time.monotonic()
        with self._lock:
            self._impro = now if impro.impro_allumee(etat) else None
            if self._impro is None:
                self._attente.fermer(now)

    def _on_transcript(self, msg):
        line = decode_transcript_line(msg.msg)
        if line is None:
            self.get_logger().warning(f"chat_transcript refusé : {msg.msg!r}")
            return
        t_ms, rattrapage = decode_transcript_extras(msg.msg)
        if t_ms is not None:
            line["t_ms"] = t_ms     # clé qui rattache un démenti à sa ligne (contrat dementi)
        now = time.monotonic()
        fermee = None
        corps = None
        entourage = None
        yeux = False
        with self._lock:
            self._transcript.append(line)
            if self._corps is not None and now - self._corps[1] <= corps_etat.PEREMPTION_S:
                corps = self._corps[0]
            if self._tableau is not None and now - self._tableau[1] <= TABLEAU_TTL_S:
                # Le tableau de la bouche (T113) : le vérificateur juge aussi la chose absente.
                entourage = personas.entourage_prompt(self._tableau[0]) or None
            # La bouche avait l'image (même topic, même âge maximal) : une chose vue n'est pas « absente ».
            yeux = (config["chat_use_image"] and self._image is not None
                    and now - self._image[1] <= contract.IMAGE_MAX_AGE_S)
            self._last_transcript_s = now
            self._scheduler.notify(line["role"], now)
            if line["role"] == "david":
                self._attente.fermer(now)       # sa parole passe avant la direction du geste
            if line["role"] == "didier":
                fermee = self._directions.replique_didier()
                if fermee is not None:
                    self._board.retirer_direction()
        if fermee is not None:
            self.get_logger().info(f"direction n°{fermee[0]} fermée ({fermee[1]})")
        # Lot S4-g : une réplique de Didier, datée, qui n'est pas elle-même un rattrapage (jamais de
        # boucle), est comparée au corps du moment — dans le thread du vérificateur, jamais ici.
        if line["role"] == "didier" and not rattrapage and t_ms is not None and corps is not None:
            self._executor_verificateur.submit(self._verifier, t_ms, line["text"], corps, entourage, yeux)

    def _on_poi_event(self, msg):
        decoded = decode_poi_event(msg.msg)
        if decoded is None:
            self.get_logger().warning(f"poi_event refusé : {msg.msg!r}")
            return
        poi, event = decoded
        now = time.monotonic()
        with self._lock:
            self._board.set_poi(poi, event, now)
            # Seul l'« enter » est un événement de scène ; l'« exit » met le
            # tableau à jour sans payer un appel.
            if event == "enter":
                self._scheduler.notify("poi", now)
                self._pending_pois.append(poi)

    def _on_route_cmd(self, msg):
        # Même tolérance que route_driver._decode (JSON ou brut) ; "on"/"off"
        # passent par route_state, seul "restart" intéresse la réflexion.
        if decode_text_payload(msg.msg) != "restart":
            return
        with self._lock:
            self._policy.reset_remarks()
            self._directions.oublier_objets()
        self.get_logger().info("route restart : objets commentés oubliés")

    def _on_route_state(self, msg):
        with self._lock:
            self._board.set_route(decode_text_payload(msg.msg))

    def _on_route_speed(self, msg):
        speed = decode_speed(msg.msg)
        if speed is None:
            # Même règle que route_driver : payload illisible ignoré, la
            # vitesse connue reste en vigueur.
            self.get_logger().warning(f"route_speed refusé : {msg.msg!r}")
            return
        with self._lock:
            self._board.set_speed(speed)

    def _on_person_box(self, msg):
        now = time.monotonic()
        with self._lock:
            self._board.update_person(msg.point.x, msg.point.y, msg.point.z, now)
            if self._last_person_s is None or now - self._last_person_s >= PERSON_REAPPEAR_S:
                self._scheduler.notify("person_appeared", now)
            self._last_person_s = now
            self._scheduler.person_seen(now)

    def _on_image(self, msg):
        with self._lock:
            self._image = (bytes(msg.data), time.monotonic())

    def _on_instruction(self, msg):
        text = decode_text_payload(msg.msg)
        with self._lock:
            self._instruction = text or None   # "" = consigne levée
            if text:
                self._scheduler.notify("instruction", time.monotonic())

    def _on_chat_state(self, msg):
        with self._lock:
            # chat_node publie l'état BRUT ("listening"), mais un `ros2 topic
            # pub` de débogage envoie souvent du JSON ("\"listening\"") : même
            # tolérance que partout ailleurs (piège vécu au banc du 23/10).
            self._chat_state = decode_text_payload(msg.msg)

    def _on_camera_source_state(self, msg):
        source = decode_camera_source(msg.msg)
        if source is None:
            self.get_logger().warning(f"camera_source_state inconnu : {msg.msg!r}")
            return
        self._camera_source = source  # affectation atomique, lue par le thread de travail

    def _on_persona_state(self, msg):
        """Changement de personnage : l'ancien transcript et ce que la
        réflexion en avait tiré (« compris », direction) sont réinjectés à
        chaque réplique -- sans purge, le nouveau personnage joue dans le
        sillage de l'ancien (vécu en sim le 2026-10-31). Le PREMIER message
        (latché reçu au démarrage) n'est pas un changement : on l'adopte sans
        rien vider. Perception, mission et consigne du régisseur ne dépendent
        pas du personnage : conservées."""
        name = decode_text_payload(msg.msg)
        with self._lock:
            changed = persona_changed(self._persona, name)
            if name:
                previous, self._persona = self._persona, name
            if changed:
                self._transcript.clear()
                self._board.reset_understanding()
                self._directions.reset()
                self._attente.fermer(time.monotonic())
        if changed:
            self.get_logger().info(
                f"persona {previous!r} -> {name!r} : transcript et direction de jeu effacés")

    def _on_reflect(self, msg):
        demande = contract.decode_reflect(msg.msg)
        if demande is None:
            self.get_logger().warning(f"demande de réflexion refusée : {msg.msg!r}")
            return
        with self._lock:
            self._deep.submit(demande)
            self._scheduler.notify("reflect", time.monotonic())
        self.get_logger().info(f"demande de réflexion reçue : {demande!r}")

    # -- cadence ---------------------------------------------------------------

    def _tick(self):
        now = time.monotonic()
        job = inputs = None
        with self._lock:
            job = self._scheduler.next_job(now, self._flights.any, self._flights.deep,
                                           impro=impro.encore_allumee(self._impro, now))
            if job is not None:
                if job.deep:
                    self._attente.fermer(now)   # Didier a demandé : la réponse prime sur la direction du geste
                token = self._flights.start(job)
                inputs = self._snapshot(now, job)
                inputs["flight_token"] = token
            text = self._board.compose(now, self._mission.summary())
            last = self._last_published
            due = (last is None and text != "") or (
                last is not None and (text != last[0] or now - last[1] >= contract.SITUATION_REPUBLISH_S))
            if due:
                self._last_published = (text, now)
        if due:
            self._situation_pub.publish(StringTime(
                msg=contract.encode_situation(text, int(time.time() * 1000)), time=0, anim=False))
        if job is not None:
            self._executor.submit(self._run_job, job, inputs)

    def _snapshot(self, now, job):
        """Entrées de l'appel LLM, copiées SOUS verrou (appelé verrou pris)."""
        image = None
        used_image = False
        if config["reflection_use_image"] and self._image is not None \
                and now - self._image[1] <= contract.IMAGE_MAX_AGE_S:
            image, used_image = self._image[0], True
        demande, demande_retry = self._deep.take() if job.deep else (None, False)
        # Remarque en marche (décision de David du 31/10) : l'objet le plus
        # récemment ENTRÉ et jamais commenté, si Didier roule. Le job consomme
        # tous les POI en attente, comme l'ordonnanceur consomme ses
        # événements (il voit la perception entière). Profond : sans objet,
        # il répond à une demande.
        pois, self._pending_pois = self._pending_pois, []
        passing_poi = None
        if not job.deep and self._roule(now):
            passing_poi = next(
                (p for p in reversed(pois) if not self._policy.already_remarked(p)), None)
        # Tableau des objets FRAIS seulement : jamais une position périmée dans la perception.
        tableau = self._tableau_frais(now)
        objets = reflection.objets_ligne(tableau)
        self._trace_objets.noter(objets)
        # Corps frais (même péremption que pour le vérificateur) : le metteur en scène le lit (T156).
        corps = self._corps[0] if self._corps is not None \
            and now - self._corps[1] <= corps_etat.PEREMPTION_S else None
        # Le jeu, et sa mémoire, seulement quand un geste peut partir (GESTE COMPOSÉ, en-tête).
        palette, cibles, memoire = None, (), self._directions.texte()
        if not job.deep and self._board.peut_jouer(now) and impro.encore_allumee(self._impro, now) \
                and self._attente.offrable(now):
            palette = self._palette
        if palette is not None:
            cibles = reflection.cibles_aller_voir(tableau, self._board.personne_en_vue(now))
            memoire = "\n".join(filter(None, (memoire, reflection.jeu_memoire(self._attente.joues(now)))))
        return dict(
            corps=corps, objets=objets, tableau=tableau, memoire=memoire, palette=palette, cibles=cibles,
            sur_sa_route=self._board.sur_sa_route(),
            transcript=list(self._transcript), perception=self._board.perception_text(now),
            mission_summary=self._mission.summary(), instruction=self._instruction,
            demande=demande, demande_retry=demande_retry, image=image, used_image=used_image,
            persona=self._persona, passing_poi=passing_poi)

    # -- thread de travail -----------------------------------------------------

    def _run_job(self, job, inputs):
        started = time.monotonic()
        try:
            messages = reflection.build_messages(
                inputs["transcript"], inputs["perception"], inputs["mission_summary"],
                inputs["instruction"], inputs["demande"], inputs["image"],
                partner=self._partner, destination=self._destination,
                persona=inputs["persona"], passing_poi=inputs["passing_poi"], objets=inputs["objets"],
                memoire=inputs["memoire"], corps=inputs["corps"], palette=inputs["palette"],
                sur_sa_route=inputs["sur_sa_route"], cibles=inputs["cibles"],
                camera_is_partner=camera_is_partner_effective(
                    self._camera_is_partner, self._camera_source))
            if job.deep:
                result = self._reflector.reflect(
                    messages, model=config["reflection_deep_model"],
                    extra_body=config["reflection_deep_extra_body"])
            else:
                result = self._reflector.reflect(messages, jeu=inputs["palette"] is not None,
                                                 **({"cibles": inputs["cibles"]} if inputs["cibles"] else {}))
            duration = time.monotonic() - started
            if result is None:
                self.get_logger().warning(
                    f"réflexion sans résultat ({job.reason}, {duration:.1f} s)")
                self._deep_failed(job, inputs)
                return
            if not self._apply_result(job, inputs, result, duration):
                self.get_logger().info(
                    f"réflexion ({job.reason}) devancée par une demande profonde : "
                    f"résultat jeté ({duration:.1f} s)")
        except Exception as exc:  # noqa: BLE001 - le spectacle continue quoi qu'il arrive
            self.get_logger().error(f"réflexion en échec ({job.reason}) : {exc!r}")
            self._deep_failed(job, inputs)
        finally:
            with self._lock:
                self._flights.finish(job)

    def _completer_verificateur(self, messages):
        """Appel LLM du vérificateur : le chemin de backend de la réflexion (Reflector), modèle,
        réglage et budget propres (vision_config « verificateur_* »)."""
        texte, _ = self._reflector.completer(
            messages, config["verificateur_model"], config["verificateur_extra_body"],
            config["verificateur_max_tokens"])
        return texte

    def _verifier(self, t_ms, replique, corps, entourage=None, yeux=False):
        """Thread du vérificateur. Faux : la ligne est marquée pour le metteur en scène, PUIS le
        démenti part (la bouche se rattrape). Pas faux, porte fermée, panne ou sortie illisible :
        rien — jamais de rattrapage par défaut."""
        started = time.monotonic()
        try:
            verdict = verificateur.verifier(self._completer_verificateur, replique, corps, entourage, yeux)
        except Exception as exc:  # noqa: BLE001 - le spectacle continue ; une panne n'est pas un démenti
            self.get_logger().warning(f"vérificateur en échec : {llm_providers.describe_error(exc)}")
            return
        if verdict is None:
            return
        with self._lock:
            marquer_faux(self._transcript, t_ms, verdict["fait"])
        self._dementi_pub.publish(StringTime(
            msg=contrat_dementi.encoder(verdict["dit"], verdict["fait"], t_ms), time=0, anim=False))
        self.get_logger().info(
            f"démenti ({time.monotonic() - started:.1f} s) : dit={verdict['dit']!r}, fait={verdict['fait']!r}")

    def _deep_failed(self, job, inputs):
        """Job profond en échec (exception ou résultat None) : demande remise
        en attente UNE fois (revue adversariale du 23/10, I5 — Didier a promis
        de revenir avec la réponse, cf. DeepRequests), puis abandonnée."""
        demande = inputs["demande"]
        if not job.deep or demande is None:
            return
        with self._lock:
            requeued = self._deep.failed(demande, inputs["demande_retry"])
            if requeued:
                self._scheduler.notify("reflect", time.monotonic())
        if requeued:
            self.get_logger().warning(f"demande de réflexion remise en attente : {demande!r}")
        else:
            self.get_logger().warning(f"demande de réflexion abandonnée : {demande!r}")

    def _apply_result(self, job, inputs, result, duration):
        """-> False si une demande profonde l'a devancée : rien n'est retenu ni envoyé."""
        now = time.monotonic()
        # Lot S4-d : l'objet nommé n'existe que s'il est DANS le tableau (sinon aucun : ni compté
        # commenté, ni « vu »/« carte » joint à la direction, T112).
        objet = reflection.objet_du_tableau(inputs["tableau"], result.objet)
        numero = remplacee = None
        trajet = result.action == reflection.ACTION_ALLER
        joue = trajet or result.action == reflection.ACTION_JOUER
        direction, redonnee = result.direction, False
        payload, non_envoye = None, "pas le moment"
        with self._lock:
            # Sous le MÊME verrou que l'envoi : une demande profonde partie entre les deux a déjà fermé l'attente du geste.
            if self._flights.superseded(job, inputs["flight_token"]):
                return False
            # Un geste attend sa réponse : ni direction, ni parole, ni arrêt d'une réflexion ordinaire. La direction
            # d'un geste ou d'un trajet, elle, s'ouvre quand il a été joué, ou à l'arrivée (_on_corps_etat).
            gele = not job.deep and self._attente.en_attente(now)
            if gele or joue:
                direction = None
            # Appel parti sous l'ANCIENNE persona et revenu après le changement :
            # son « compris »/sa direction décrivent l'ancien personnage, on les jette.
            meme_persona = inputs["persona"] == self._persona
            if meme_persona:
                if direction:
                    numero, remplacee = self._directions.ouvrir(direction, objet.nom if objet else None)
                    if numero is None:
                        direction, redonnee = None, True    # déjà donnée (même texte) : « rien ne change »
                self._board.set_reflection(result.situation, direction, now)
            changes = self._mission.apply(result.mission_update)
            # La direction encore à jouer vaut mieux que la situation : l'IA vient de dire qu'elle tient toujours.
            en_attente = self._directions.a_dire() if meme_persona and not (gele or joue or job.deep) else None
            text = direction or (en_attente[1] if en_attente else result.situation)
            # Parler en roulant (T297) suppose qu'un « stop » crié pendant la réplique arrête les roues : simulation seule.
            personne = self._board.personne_en_vue(now) and (config["chat_move_enabled"] or not self._roule(now))
            parler = result.parler or (result.action == reflection.ACTION_RIEN and en_attente is not None
                                       and self._policy.silence_installe(now, self._last_transcript_s, personne))
            # `text` D'ABORD : allow() consomme l'objet croisé quand il accorde
            # un tour en marche — un résultat sans texte ne doit pas le brûler, ni STOP IMPRO.
            # L'impro se relit ICI : elle a pu s'éteindre pendant l'appel (4-7 s).
            # Rien de l'ancien personnage ne sort, ni parole (réponse profonde comprise) ni arrêt ; la mission, elle, reste.
            initiative = meme_persona and not gele and impro.encore_allumee(self._impro, now)
            speak = bool(text) and meme_persona and (initiative or job.deep) and self._policy.allow(
                parler, job.deep, self._chat_state, now,
                self._last_transcript_s, self._last_spontaneous_s,
                moving=self._roule(now), passing_poi=inputs["passing_poi"], personne=personne)
            if speak:
                self._last_spontaneous_s = now
                if numero is not None or en_attente is not None:
                    self._directions.servie(numero if numero is not None else en_attente[0])
            # moving=False : la règle du 31/10 (en roulant, seulement l'objet croisé) borne la PAROLE, jamais le corps
            # (28/12). Elle s'applique quand la direction est servie, comme l'écart de parole ; le geste a le sien.
            ecart_depuis = max((t for t in (self._last_spontaneous_s, self._attente.dernier_depart) if t is not None),
                               default=None)
            if joue and meme_persona and initiative and self._policy.allow(
                    True, False, self._chat_state, now, self._last_transcript_s, ecart_depuis, moving=False, geste=True):
                try:
                    payload = impro.encoder_proposition(result.action, result.cible, result.raison,
                                                        self._attente.prochain, result.geste)
                except (ValueError, RecursionError) as exc:
                    non_envoye = repr(exc)
                else:
                    self._attente.proposer(result.direction, objet, result.raison, now, inputs["passing_poi"], trajet)
        if payload is not None:
            self._proposition_pub.publish(StringTime(msg=payload, time=0, anim=False))
        if joue:
            self.get_logger().info(f"{'trajet' if trajet else 'geste'} {'proposé' if payload else 'pas envoyé (' + non_envoye + ')'} : "
                                   f"{result.cible if trajet else str(result.geste)[:300]}")
        if result.geste_rejete:
            self.get_logger().info("« jouer » sans geste lisible : rien")
        if result.cible_rejetee:
            self.get_logger().info("« aller_voir » sans cible, ou hors de la liste donnée : rien")
        if redonnee:
            self.get_logger().info(f"direction déjà donnée, pas rouverte : {result.direction!r}")
        if numero is not None:
            self.get_logger().info(
                f"direction n°{numero} ouverte (action={result.action}, objet="
                f"{objet.nom if objet else None!r})" + (f", n°{remplacee} remplacée" if remplacee else ""))
        if result.action == reflection.ACTION_ARRET and initiative:
            # T111 : PROPOSÉE au sélecteur, qui seul décide (route qui roule, séance, ni verrou
            # ni ordre de David) ; publiée AVANT la parole, pour que l'état du corps la précède.
            self._proposition_pub.publish(StringTime(msg=impro.encoder_proposition(
                impro.PROPOSITION_ARRET, objet.nom if objet else None,
                result.raison or result.direction or ""), time=0, anim=False))
            self.get_logger().info(f"proposition au sélecteur : s'arrêter ({result.raison!r})")
        for change in changes:
            self.get_logger().info(f"mission : {change}")
        if changes:
            self._publish_mission()
        self.get_logger().info(
            f"réflexion ({job.reason}) : {'profonde' if job.deep else 'ordinaire'}, "
            f"{duration:.1f} s, image={'oui' if inputs['used_image'] else 'non'}, geste offert={'oui' if inputs.get('palette') is not None else 'non'}, "
            f"objet croisé={inputs['passing_poi']!r}, "
            f"direction={result.direction!r}, action={result.action} "
            f"(envoyé={speak}, raison={result.raison!r})")
        if speak:
            # T112 : la direction porte ce que Didier sait de son objet (« vu » ou « carte »).
            self._prompt_pub.publish(StringTime(
                msg=contract.encode_prompt(reflection.direction_pour_bouche(text, objet), result.raison,
                                           due=job.deep),
                time=0, anim=False))
        return True

    def _publish_mission(self):
        with self._lock:
            payload = json.dumps(self._mission.to_dict(), ensure_ascii=False)
        self._mission_pub.publish(StringTime(msg=payload, time=0, anim=False))

    def destroy_node(self):
        # Pas d'attente de l'appel LLM en vol (jusqu'à REQUEST_TIMEOUT_S) :
        # le process s'arrête, le thread est abandonné.
        self._executor.shutdown(wait=False, cancel_futures=True)
        self._executor_verificateur.shutdown(wait=False, cancel_futures=True)
        super().destroy_node()


def main(args=None):
    # Même doctrine que chat_node.main : les modules purs journalisent via
    # logging stdlib, invisible sans handler.
    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s [%(name)s] %(levelname)s %(message)s",
    )
    logging.getLogger("didier_vision").setLevel(logging.INFO)

    rclpy.init(args=args)
    try:
        node = ReflectionNode()
    except ReflectionStartupError:
        rclpy.try_shutdown()
        raise SystemExit(1)

    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
