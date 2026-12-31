import json
import logging
import os
import random

from dadou_utils_ros.utils.time_utils import TimeUtils
from didier_core.robot_static import STOP_ANIMATION_KEYS, TYPES, RANDOM_ANIMATION_LOW, \
    RANDOM_ANIMATION_HIGH, STOP_KEY, RANDOM_TYPE
from theatre_contrats.organs import AUDIO, NECK, FACE, WHEELS, LEFT_ARM, RIGHT_ARM, LEFT_EYE, RIGHT_EYE, \
    ROBOT_LIGHTS
from theatre_contrats.topics import ANIMATION, LIGHTS
from theatre_contrats.keys import AUDIOS, KEY, KEYS, FACES, NAME, DURATION, RANDOM, STOP, TYPE
from dadou_utils_ros.constantes import JSON_DIRECTORY
from didier_core.robot_static import AUDIOS_DIRECTORY, SEQUENCES_DIRECTORY
from didier_core.actions.abstract_json_actions import AbstractJsonActions, signature_disque
from didier_core.sequences.track import Track
from didier_core.sequences.random_animation_start import RandomAnimationStart
from theatre_contrats import bugs_joues, donnees, geste_libre
from theatre_contrats.domaine import est_sim

# Lot S4-b (T94, décision du 08/12 : le dodelinement de « parle » est GARDÉ, un regard demandé passe
# au-dessus) : un `look` reçu pendant la séquence de parole fait taire ses pistes cou et yeux
# (donnees.PISTES_DU_REGARD) le temps de la tenue, plus l'aller ET le retour du cou (gaze_follower,
# réglages validés : course 50 ± 20 au gain 20 ; aller à 1,5 consigne par tick à 10 Hz ≈ 1,4 s, la
# tenue comptée dès l'arrivée ; retour à 1,0 par tick ≈ 2,0 s). Ensuite la piste est rejouée depuis
# son début : le dodelinement reprend. Relecture Fable de S4-b : 2 s ne couvraient que l'aller,
# le dodelinement tiraillait le cou pendant son retour.
REGARD_APPROCHE_MS = 3500

# Barrière de jeu (lot L1d-2, décision 7 ter) : raison publiée sur roues_refusees.
RAISON_ROUES_NON_VALIDEES = "non_validee_sim"

# Marque, dans le dict d'arrêt rendu au nœud, que « stop » ne part pas à l'audio (lot B2a, 25/12).
# Fin NORMALE (process) : des séquences du spectacle ont un son plus long qu'elles (upload-cerveau,
# breakdown…), il finit seul. `animation false` (update) : la bouche en envoie un à chaque fin de
# phrase ; il n'arrête que le son de la séquence qu'il coupe. Un vrai STOP envoie « stop » à `audio`.
LAISSER_LE_SON = "laisser_le_son"
# Même dict, fin NORMALE seulement : sons pas encore émis (keyframe à 100 %), à émettre une fois (T178).
SONS_DE_FIN = "sons_de_fin"


def exiger_validation_roues(parametre, environ):
    """Barrière roues effective : levée SEULEMENT si le paramètre la lève ET que le domaine
    est la simulation (43, lu par theatre_contrats.domaine, D12). Sur le robot (42) ou un domaine
    illisible, elle tient toujours."""
    return not (parametre is False and est_sim(environ.get("ROS_DOMAIN_ID")))


class AnimationManager(AbstractJsonActions):

    def __init__(self, config, json_manager):
        # État par instance (était au niveau classe = partagé entre instances,
        # piège Python). Mêmes valeurs par défaut ; random_duration est réécrit
        # plus bas avec un tirage aléatoire.
        self.current_key = None
        self.playing = False
        self.start = False
        self.last_time = 0
        self.timeout = 0
        self.random_duration = 0
        self.last_random = 0
        self.datas = None
        self.duration = 0
        self.audios_animation = None
        self.left_arm_animation = None
        self.right_arm_animation = None
        self.left_eye_animation = None
        self.right_eye_animation = None
        self.necks_animation = None
        self.faces_animation = None
        self.lights_animation = None
        self.wheels_animation = None
        self.current_animation = None
        # Barrière de jeu roues (L1d-2) : vraie par défaut ; le nœud la pose depuis son
        # paramètre exiger_validation_roues (faux en sim seulement, voir exiger_validation_roues).
        self.exiger_validation_roues = True
        self.refus_roues = []  # {name, raison} à publier sur roues_refusees, vidé par le nœud
        # Fin (ms) du regard demandé qui passe au-dessus de la parole (regard_demande) ; 0 = aucun.
        self.regard_jusqu_a = 0

        self.config = config
        super().__init__(config=config, json_manager=json_manager, action_type=ANIMATION, sequence_dir=self.config[SEQUENCES_DIRECTORY])
        self.stop_keys = self.config[STOP_ANIMATION_KEYS]
        self.random_animation_sequence = []
        self.random_duration = random.randint(self.config[RANDOM_ANIMATION_LOW], self.config[RANDOM_ANIMATION_HIGH])
        RandomAnimationStart.value = TimeUtils.current_milli_time()
        logging.debug("random duration time {}".format(self.random_duration))
        self.load_random_animation_sequences()
        self.relire_registre()

    def data_dir(self):
        return os.path.dirname(os.path.normpath(self.config[JSON_DIRECTORY]))

    def relire_registre(self):
        """Registre des validations sim (json/validations-sim.json), relu au démarrage et après
        chaque séquence écrite par le robot. Illisible = ERROR et registre vide : aucune piste
        roues ne joue (sens sûr)."""
        try:
            self.registre = donnees.lire_registre(self.data_dir())
        except (OSError, ValueError) as e:
            logging.error("registre des validations sim illisible, aucune piste roues ne jouera : %s", e)
            self.registre = donnees.registre_vide()

    def roues_autorisees(self, sequence):
        """Vrai si la piste roues de `sequence` peut jouer : barrière levée (sim), piste vide,
        ou empreinte {duration, wheels} validée au registre pour le FICHIER chargé (un homonyme
        non validé refuse aussi : le registre est indexé par <dossier>/<nom>)."""
        if not self.exiger_validation_roues:
            return True
        chemin = self.chemins_sequences.get(sequence[NAME])
        return chemin is not None and donnees.roues_validees(self.registre, chemin, sequence)

    def bug_garde(self, sequence):
        """Vrai si David a marqué « garder » la version CHARGÉE de ce bug joué (empreinte du fichier,
        sans le nom que le chargeur ajoute). Registre illisible = vide = refus."""
        chemin = self.chemins_sequences.get(sequence[NAME])
        contenu = {cle: valeur for cle, valeur in sequence.items() if cle != NAME}
        return chemin is not None and bugs_joues.garde_par_david(self.registre, chemin, donnees.empreinte(contenu))

    def load_random_animation_sequences(self):
        random_types = []
        if RANDOM_TYPE in self.config and self.config[RANDOM_TYPE]:
            random_types = self.config[RANDOM_TYPE]

        for seq_key in self.sequences_name.keys():
            sequence = self.sequences_name[seq_key]

            if TYPES in sequence.keys():
                for t in sequence[TYPES]:
                    if t in random_types:
                        self.random_animation_sequence.append(sequence[NAME])
                        continue

    def recharger_sequence(self, name):
        """Lot L1d (rechargement à chaud) : relit DU DISQUE la séquence `<dossier>/<nom>` que
        le robot vient d'écrire (verdict ok sur data_edit_result). Le verdict ne porte aucun
        contenu : un verdict forgé ne fait que relire un fichier. Illisible = ERROR, ancienne
        version gardée. La séquence en cours finit sur ses pistes déjà construites
        (Track.emissions au départ) : aucune piste ne change en plein jeu."""
        chemin = os.path.join(self.config[SEQUENCES_DIRECTORY], name + ".json")
        signature = signature_disque(chemin)
        try:
            with open(chemin, encoding="utf-8") as f:
                nouvelle = json.load(f)
            touche = nouvelle[KEYS]
        except (OSError, ValueError, KeyError, TypeError) as e:
            logging.error("rechargement de la séquence %s impossible, ancienne version gardée : %s", name, e)
            return False
        nom = os.path.basename(name)  # le chargeur indexe par nom de fichier nu
        nouvelle[NAME] = nom
        ancienne = self.sequences_name.get(nom)
        for cle in [c for c, seq in self.sequences_key.items() if seq is ancienne]:
            del self.sequences_key[cle]
        self.sequences_key[touche] = nouvelle
        self.sequences_name[nom] = nouvelle
        self.chemins_sequences[nom] = name
        self.signatures_sequences[nom] = signature
        self.relire_registre()  # « le même verdict fait relire le registre » (décision 9)
        self.random_animation_sequence = []
        self.load_random_animation_sequences()
        logging.info("séquence %s rechargée", name)
        return True

    def relire_si_modifie(self, msg):
        """Rechargement DÉTERMINISTE au départ d'une séquence (fumée rouge du 18/11 : le play
        arrivé 1 ms avant le verdict data_edit_result a joué l'ancienne version ; deux topics
        de deux émetteurs n'ont aucun ordre garanti, et l'exécuteur sert `animation` avant
        `data_edit_result` quand les deux attendent). Le fichier de la séquence demandée est
        comparé à sa signature de dernière lecture : changé = relu ici, avant de construire les
        pistes. Une séquence créée mais pas encore au catalogue est cherchée sous sequences/
        (nom de fichier nu, une seule correspondance). Le verdict reste utile (changement de
        touche, tirage aléatoire) ; il n'est plus nécessaire pour jouer la bonne version."""
        nom = msg.get(ANIMATION) if isinstance(msg.get(ANIMATION), str) else None
        if nom is None and isinstance(msg.get(KEY), str) and msg[KEY] in self.sequences_key:
            nom = self.sequences_key[msg[KEY]][NAME]
        if not nom:
            return
        relatif = self.chemins_sequences.get(nom) or self._chercher_sequence_creee(nom)
        if relatif is None:
            return
        fichier = os.path.join(self.config[SEQUENCES_DIRECTORY], relatif + ".json")
        signature = signature_disque(fichier)
        if signature is None or signature == self.signatures_sequences.get(nom):
            return
        logging.info("séquence %s modifiée sur le disque depuis sa lecture : relue avant de jouer", relatif)
        self.recharger_sequence(relatif)

    def _chercher_sequence_creee(self, nom):
        """`<dossier>/<nom>` du SEUL fichier sequences/**/<nom>.json, sinon None (absent ou
        ambigu : on ne devine pas). Seulement pour un nom inconnu : coût nul en jeu courant."""
        racine = self.config[SEQUENCES_DIRECTORY]
        trouves = [os.path.relpath(os.path.join(d, nom + ".json"), racine)[:-len(".json")]
                   for d, _, fichiers in os.walk(racine) if nom + ".json" in fichiers]
        return trouves[0].replace(os.sep, "/") if len(trouves) == 1 else None

    def random(self):
        # Non branché — futur mode autonome : déclenche une animation aléatoire
        # au bout d'un délai. Aucun node ne l'appelle pour l'instant.
        if TimeUtils.is_time(RandomAnimationStart.value, self.random_duration):
            if len(self.random_animation_sequence) > 0:
                random_index = random.randint(0, len(self.random_animation_sequence)-1)
                RandomAnimationStart.value = TimeUtils.current_milli_time()
                self.update({ANIMATION: self.random_animation_sequence[random_index]})
                self.random_duration = random.randint(self.config[RANDOM_ANIMATION_LOW],
                                                      self.config[RANDOM_ANIMATION_HIGH])
                logging.info('random animation {}'.format(self.random_animation_sequence[random_index]))

    def update(self, msg):
        logging.info("incoming msg {}".format(msg))
        if msg and KEY in msg and msg[KEY] in self.config[STOP_KEY]:
            return msg.update(self.stop())
        elif ANIMATION in msg and not msg[ANIMATION]:
            msg[LAISSER_LE_SON] = not (self.state_name() and self.audios_animation.has_data)
            self.stop()
        elif RANDOM in msg:
            logging.info("activate random {}".format(msg[RANDOM]))
            self.config[RANDOM] = msg[RANDOM]
        elif ANIMATION in msg and isinstance(msg[ANIMATION], dict) and geste_libre.CLE in msg[ANIMATION]:
            return self.jouer_geste(msg[ANIMATION]) or msg
        elif ANIMATION in msg and isinstance(msg[ANIMATION], dict) and TYPE in msg[ANIMATION]:
            logging.info("random animation {}".format(msg[ANIMATION][TYPE]))
            rand_sequence = self.get_random_sequence(msg[ANIMATION][TYPE])
            return self.get_animation({ANIMATION: rand_sequence}) or msg
        elif ANIMATION in msg:
            return self.get_animation(msg) or msg

        return msg

    def get_animation(self, msg):
        """Démarre la séquence demandée. -> les « stop » à publier tout de suite pour celle qu'elle
        remplace ({} si aucune)."""
        animation = self.get_sequence(msg, False)

        if not animation:
            #self.duration = 0
            return {}

        # T196 (26/12) : un fichier posé à la main dans bugs-joues/ n'a été jugé par personne. Hors contrat, ou
        # rangé ailleurs (le sélecteur ne surveille que ce dossier), il n'est pas joué ; la séquence en cours continue.
        dossier = self.chemins_sequences.get(animation[NAME], "").split("/")[0]
        if bugs_joues.est_bug_joue(animation) or dossier == bugs_joues.DOSSIER:
            erreurs = bugs_joues.verifier_deroule(animation)
            if dossier != bugs_joues.DOSSIER:
                erreurs.append("hors du dossier {}/".format(bugs_joues.DOSSIER))
            if erreurs:
                logging.warning("bug joué %s NON JOUÉ, hors contrat : %s", animation[NAME], " ; ".join(erreurs))
                return {}

        # Lot B2 (25/12) : un bug joué bouge le cou et les bras ; le vrai robot n'en joue aucun
        # avant le protocole caméra hors sol (marque du fichier), NI sans le « garder » de David sur
        # cette version (lot B2 bis, registre des validations). Ici pour couvrir tout déclencheur
        # (page, sélecteur, topic à la main). Ne peut que retirer un mouvement : la séquence en
        # cours, s'il y en a une, continue.
        if bugs_joues.est_bug_joue(animation) and not est_sim(os.environ.get("ROS_DOMAIN_ID")):
            if bugs_joues.bloque_hors_sim(animation):
                logging.warning("bug joué %s NON JOUÉ : vrai robot, après le protocole caméra seulement",
                                animation[NAME])
                return {}
            if not self.bug_garde(animation):
                logging.warning("bug joué %s NON JOUÉ : vrai robot, David ne l'a pas marqué « garder »",
                                animation[NAME])
                return {}

        duree = animation[DURATION]
        if DURATION in msg and msg[DURATION] != 0:
            if bugs_joues.est_bug_joue(animation):
                # Étirer un bug étirerait ses pivots : le contrat a borné la durée du FICHIER.
                logging.warning("durée demandée %r ignorée : le bug joué %s dure %s ms (son fichier)",
                                msg[DURATION], animation[NAME], duree)
            else:
                duree = msg[DURATION]
        return self._demarrer(animation, duree)

    def jouer_geste(self, demande):
        """Geste composé (L2a, contrat theatre_contrats.geste_libre), reçu entier et sans fichier. Rejugé ici :
        l'émetteur n'est pas cru. La durée du message est ignorée (l'étirer étirerait ses pivots). -> comme
        get_animation. Refusé, la séquence en cours continue."""
        # Vrai robot : aucun, tant que les bras ne sont pas étalonnés (T181) ni le protocole caméra passé (spec I3 R4).
        if not est_sim(os.environ.get("ROS_DOMAIN_ID")):
            logging.warning("geste composé REFUSÉ : simulation seulement")
            return {}
        try:
            references = donnees.charger_references(self.data_dir(), self.config[AUDIOS_DIRECTORY])
        except (OSError, ValueError) as e:
            logging.error("geste composé REFUSÉ, données du robot illisibles : %s", e)
            return {}
        geste = demande[geste_libre.CLE]
        erreurs = geste_libre.verifier(geste, references)
        if len(demande) != 1:
            erreurs.append("« {} » est la seule clé attendue".format(geste_libre.CLE))
        if erreurs:
            logging.warning("geste composé REFUSÉ, hors contrat : %s", " ; ".join(erreurs[:5]))
            return {}
        return self._demarrer(geste, geste[DURATION])

    def _demarrer(self, animation, duree):
        """Le SEUL chemin de construction des pistes : un fichier (get_animation) ou un geste composé, déjà jugé.
        -> les « stop » de la séquence remplacée."""
        coupures = self.couper_remplacee(animation[NAME])
        self.current_animation = animation
        logging.info('start animation {}'.format(self.current_animation[NAME]))
        if animation[NAME] != donnees.SEQUENCE_PAROLE:
            self.regard_jusqu_a = 0   # une séquence de spectacle reprend la tête (arbitrage inchangé)

        self.playing = True
        self.start = True
        self.duration = duree

        self.last_time = TimeUtils.current_milli_time()
        self.last_random = TimeUtils.current_milli_time()

        logging.info(animation)

        # Track.emissions : la piste est la liste de keyframes sous la clé du
        # dict d'animation (current_animation.get(KEY)). Clé absente/vide ->
        # emissions([]) -> has_data False (exactement l'ancien Animation).
        now = TimeUtils.current_milli_time()
        self.audios_animation = Track.emissions(self.current_animation.get(AUDIOS), self.duration, now)
        self.left_arm_animation = Track.emissions(self.current_animation.get(LEFT_ARM), self.duration, now)
        self.right_arm_animation = Track.emissions(self.current_animation.get(RIGHT_ARM), self.duration, now)
        self.left_eye_animation = Track.emissions(self.current_animation.get(LEFT_EYE), self.duration, now)
        self.right_eye_animation = Track.emissions(self.current_animation.get(RIGHT_EYE), self.duration, now)
        self.necks_animation = Track.emissions(self.current_animation.get(NECK), self.duration, now)
        self.faces_animation = Track.emissions(self.current_animation.get(FACES), self.duration, now)
        self.lights_animation = Track.emissions(self.current_animation.get(ROBOT_LIGHTS), self.duration, now)
        # Barrière de jeu (L1d-2, décision 7 ter, exception nommée de la décision 18) : une
        # piste roues non validée en sim est construite VIDE — elle ne peut que retirer un
        # mouvement ; le reste de la séquence joue. La chaîne roues n'est pas touchée.
        roues = self.current_animation.get(WHEELS)
        if roues and not self.roues_autorisees(self.current_animation):
            roues = None
            refus = {NAME: self.current_animation[NAME], "raison": RAISON_ROUES_NON_VALIDEES}
            self.refus_roues.append(refus)
            logging.warning("piste roues de %s NON JOUÉE : non validée en sim (registre des validations)",
                            self.current_animation[NAME])
        self.wheels_animation = Track.emissions(roues, self.duration, now)
        return coupures

    def couper_remplacee(self, nom):
        """Une séquence remplacée en plein jeu rend son son, le cou, les bras, les yeux et les roues (lot B2a) :
        sans « stop », un mode aléatoire armé par elle continuait jusqu'à son échéance de secours, et
        refusait même celui de la suivante (Servo.update). Seulement les pistes qu'ELLE avait. La même
        relancée (« parle », à chaque phrase) garde les siennes : recentrer le cou à chaque phrase se
        verrait. Roues : le pont en fait un Twist nul tout de suite, sans attendre le deadman (400 ms) ; la même
        relancée aussi, un bug relancé en plein pivot recommence par l'arrêt. Deux gestes composés portent le même
        nom sans être le même : le second coupe tout, sinon un bras levé par le premier y resterait."""
        if not self.state_name():
            return {}
        pistes = {AUDIO: self.audios_animation, NECK: self.necks_animation,
                  LEFT_ARM: self.left_arm_animation, RIGHT_ARM: self.right_arm_animation,
                  LEFT_EYE: self.left_eye_animation, RIGHT_EYE: self.right_eye_animation,
                  WHEELS: self.wheels_animation}
        if self.state_name() == nom and nom != geste_libre.NOM:
            pistes = {WHEELS: self.wheels_animation}
        return {cle: STOP for cle, piste in pistes.items() if piste.has_data}

    def regard_demande(self, hold_ms):
        """Un regard demandé (topic `look`) pendant la séquence de PAROLE (T94) : ses pistes cou et
        yeux se taisent hold_ms + REGARD_APPROCHE_MS, puis sont rejouées depuis leur début (le
        dodelinement reprend). -> les messages à publier tout de suite : un « stop » à ces servos,
        qui coupe leur mode random déjà armé (sinon il continuerait de tirer contre le regard ;
        un « stop » les recentre, le regard de gaze_follower suit dans le même instant). Hors de
        « parle » : rien (une séquence de spectacle garde la tête, gaze_follower ignore le regard)."""
        if self.state_name() != donnees.SEQUENCE_PAROLE:
            return {}
        now = TimeUtils.current_milli_time()
        if now < self.regard_jusqu_a:
            # Un regard tient déjà la tête (relecture Fable de S4-b) : la fenêtre s'allonge, sans
            # nouveau « stop » — il recentrerait le cou pendant la tenue du regard en cours. Le
            # random est déjà coupé et les pistes déjà rembobinées.
            self.regard_jusqu_a = max(self.regard_jusqu_a, now + int(hold_ms) + REGARD_APPROCHE_MS)
            return {}
        self.regard_jusqu_a = now + int(hold_ms) + REGARD_APPROCHE_MS
        # Pistes rembobinées sur le début de la séquence : leurs keyframes déjà émises redeviennent
        # dues, et partiront à la fin du regard (fill_event).
        self.necks_animation = Track.emissions(self.current_animation.get(NECK), self.duration, self.last_time)
        self.left_eye_animation = Track.emissions(self.current_animation.get(LEFT_EYE), self.duration, self.last_time)
        self.right_eye_animation = Track.emissions(self.current_animation.get(RIGHT_EYE), self.duration,
                                                   self.last_time)
        logging.info("regard demandé pendant la parole : cou et yeux rendus au regard %d ms",
                     self.regard_jusqu_a - now)
        return {piste: STOP for piste in donnees.PISTES_DU_REGARD}

    def stop(self):
        if self.playing:
            logging.info('stop animation')
            self.playing = False
        return {ANIMATION: False}

    def remaining_ms(self):
        if not self.playing:
            return 0
        elapsed = TimeUtils.current_milli_time() - self.last_time
        return max(0, int(self.duration - elapsed))

    def state_name(self):
        """Nom de la séquence en cours, ou "" au repos — publié latché par le
        node sur le topic animation_state (arbitrage amont : les comportements
        autonomes gaze/chat se taisent tant qu'une séquence a la main,
        cf. docs/etude-arbitrage-actionneurs.md lot B)."""
        if not self.playing or not self.current_animation:
            return ""
        return self.current_animation[NAME]

    def process(self):
        if self.playing and TimeUtils.is_time(self.last_time, self.duration):
            # Le son SEUL est soldé : une keyframe roues, cou ou bras à 100 % ne doit rien relancer.
            # Une séquence qui finit sur « stop » (eternel-show/stop) l'obtient par ce même chemin.
            return {**self.stop(), LAISSER_LE_SON: True, SONS_DE_FIN: self.audios_animation.solder()}

        if not self.playing:
            return {}

        events = {}

        if self.start:
            events[ANIMATION] = True
            events[DURATION] = self.duration
            self.start = False

        self.fill_event(events, AUDIO, self.audios_animation)
        self.fill_event(events, LEFT_ARM, self.left_arm_animation)
        self.fill_event(events, RIGHT_ARM, self.right_arm_animation)
        self.fill_event(events, LEFT_EYE, self.left_eye_animation)
        self.fill_event(events, RIGHT_EYE, self.right_eye_animation)
        self.fill_event(events, NECK, self.necks_animation)
        self.fill_event(events, WHEELS, self.wheels_animation)
        self.fill_event(events, FACE, self.faces_animation)
        self.fill_event(events, ROBOT_LIGHTS, self.lights_animation)
        if len(events) > 0:
            # debug (et non warning) : ce log tombe à CHAQUE tick actif d'animation
            # (20 Hz depuis TICK_PERIOD_S) -> écriture fichier sur SD en boucle chaude.
            logging.debug('update animation {} with values {}'.format(self.current_animation[NAME], events))
            events[ANIMATION] = True
        return events

    def fill_event(self, events, key, track):
        if not track or not track.has_data:
            return
        if key in donnees.PISTES_DU_REGARD and TimeUtils.current_milli_time() < self.regard_jusqu_a:
            return   # T94 : le regard demandé a la tête ; la keyframe attend (Track la garde due)
        event_action = track.poll(TimeUtils.current_milli_time())
        # `if event_action:` (et non `is not None`) : on conserve exactement le
        # comportement historique — une valeur falsy (servo 0.0, roues [0, 0])
        # n'est PAS transmise. C'est le « quirk latent » consigné dans CLAUDE.md
        # (une paire [0, 0] passait au plancher MIN_PWM) : le refactoring ne doit
        # rien changer à la sémantique, seulement au moteur temporel.
        if event_action:
            events[key] = event_action
