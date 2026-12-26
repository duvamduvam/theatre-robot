import logging.config
import os

from dadou_utils_ros.files.files_utils import FilesUtils
from dadou_utils_ros.utils.time_utils import TimeUtils
from didier_core.robot_static import MOUTH_VISUALS_PATH, EYE_VISUALS_PATH, LIGHTS_PIN, MOUTHS, \
    RIGHT_EYES, LEFT_EYES
from theatre_contrats.organs import FACE
from theatre_contrats.topics import ANIMATION
from theatre_contrats.keys import NAME, DURATION, LOOP, KEY, DEFAULT, STOP
from didier_core.robot_static import BASE_PATH, JSON_EXPRESSIONS
from didier_core.actions.abstract_json_actions import AbstractJsonActions, signature_disque
from didier_core.sequences.track import Track
from didier_core.visual.image_mapping import ImageMapping
from didier_core.visual.visual import Visual


#TODO wrong file name

class Face(AbstractJsonActions):
    # Les tables ImageMapping sont immuables (construites une fois, jamais mutées) :
    # elles restent au niveau classe. `visuals` (dict rempli à load_visuals) est en
    # revanche un état mutable -> initialisé par instance dans __init__ (piège Python).
    mouth_image_mapping = ImageMapping.mouth()
    eye_image_mapping = ImageMapping.eye()

    # Zones du strip (source unique). Yeux nommés VU DE FACE (spectateur) :
    # la mire couleurs du 2026-07-11 a montré que les pistes left/right
    # étaient croisées. Câblage CONTIGU, sans trous (mire bordure) :
    # bouche 0-383, œil droit 384-447, œil gauche 448-511. Les anciens
    # starts 385/449 décalaient tout le contenu d'une LED (« animations
    # 6x6 collées à gauche »).
    MOUTH_START = 0
    LEYE_START = 448
    REYE_START = 384

    mouth = None
    leye = None
    reye = None

    default = "default"

    element_duration = 0
    start_time = 0

    current_face = ""
    # Lumière du corps liée à l'expression en cours (champ `corps`, étude visage §12.6) et
    # compteur de changements d'expression : lights_node les lit à chaque tick.
    corps = None
    changements = 0

    # Bouche parlante (topic bouche) : la piste « parle » posée sur la seule zone bouche, et son
    # échéance de sécurité. bouche_parlante : l'expression en cours a déjà sa bouche qui parle.
    parole = None
    parole_depuis = 0
    parole_duree = 0
    parole_absente_dite = False
    bouche_parlante = False

    def __init__(self, config, json_manager,  strip):
        super().__init__(config=config, json_manager=json_manager, json_file=config[JSON_EXPRESSIONS], action_type=FACE)
        logging.debug("start face with pin " + str(config[LIGHTS_PIN]))
        self.visuals = {}
        self.config = config
        self.strip = strip
        self.load_visuals()
        self.update({FACE: self.default})

    def load_visuals(self):

        mouth_names = FilesUtils.get_folder_files(self.config[MOUTH_VISUALS_PATH])
        eye_names = FilesUtils.get_folder_files(self.config[EYE_VISUALS_PATH])

        for visual_path in mouth_names + eye_names:
            visual = Visual(visual_path)
            self.visuals[visual.name] = visual

    def recharger(self, image=None):
        """Lot L1d (rechargement à chaud, verdict ok sur data_edit_result) : relit
        expressions.json et, pour une image, le SEUL fichier `<zone>/<nom>` écrit (illisible =
        ERROR, ancienne image gardée). L'affichage en cours n'est pas touché ; la nouvelle
        version s'applique à la commande suivante — y compris si elle redemande l'expression
        affichée (sinon update() ne ferait que relancer son chrono)."""
        if self.relire_entrees():
            self.current_face = ""
        if image is None:
            return
        zone, nom = image.split("/")
        dossier = self.config[MOUTH_VISUALS_PATH] if zone == "mouth" else self.config[EYE_VISUALS_PATH]
        try:
            visual = Visual(os.path.join(dossier, nom + ".png"))
        except Exception as e:  # imageio lève des types variés selon le format reçu
            logging.error("rechargement de l'image %s impossible, ancienne gardée : %s", image, e)
            return
        self.visuals[visual.name] = visual
        logging.info("image %s rechargée", image)

    def relire_si_modifie(self, msg):
        """Rechargement déterministe (lot fiab-edition, voir signature_disque) : expressions.json
        changé sur le disque depuis sa lecture = relu avant de résoudre la commande. Les IMAGES
        restent relues sur verdict seulement (data_edit_result)."""
        if signature_disque(self.chemin_json()) != self.signature_json:
            logging.info("%s modifié sur le disque depuis sa lecture : relu avant d'afficher", self.json_file)
            self.recharger()

    def get_visual(self, name):
        if name in self.visuals.keys():
            return self.visuals[name]
        else:
            logging.error("no visual name : " + name)

    def parts(self):
        # Triplets (piste, start_pixel, table). Le start_pixel ne vit plus dans
        # la piste (Track est générique) : il est réassocié ici. Chaque partie
        # rend avec SA table : la bouche (serpentin 6 matrices) et les yeux
        # (matrice unique) n'ont pas le même câblage.
        return ((self.mouth, self.MOUTH_START, self.mouth_image_mapping),
                (self.leye, self.LEYE_START, self.eye_image_mapping),
                (self.reye, self.REYE_START, self.eye_image_mapping))

    def update(self, msg):
        logging.info("incoming msg {}".format(msg))

        if msg[FACE] == STOP:
            self.update({FACE: self.default})

        json_seq = self.get_sequence(msg, True)
        if not json_seq:
            return msg

        if self.current_face == json_seq[NAME]:
            self.start_time = TimeUtils.current_milli_time()
            return msg

        self.current_face = json_seq[NAME]
        self.corps = json_seq.get("corps")
        self.changements += 1

        logging.info("update face sequences : " + json_seq[NAME])

        if ANIMATION in msg and msg[ANIMATION]:
            self.loop = True
        else:
            self.loop = json_seq[LOOP]
        if DEFAULT in json_seq:
            self.default = json_seq[NAME]
        self.element_duration = json_seq[DURATION]
        self.start_time = TimeUtils.current_milli_time()
        # Sémantique documentée (generate_expressions.py) : la frame [t, image]
        # est affichée JUSQU'À t*duration, la première de 0 à t0. L'ancien
        # moteur émettait chaque frame À SON propre t (un cran de retard) :
        # le « rire » de joie ne s'affichait qu'un éclair en fin de cycle.
        self.mouth = Track.frames(json_seq[MOUTHS], self.element_duration, self.loop, self.start_time)
        self.leye = Track.frames(json_seq[LEFT_EYES], self.element_duration, self.loop, self.start_time)
        self.reye = Track.frames(json_seq[RIGHT_EYES], self.element_duration, self.loop, self.start_time)
        # Les images qui parlent se reconnaissent à leur nom (parle, diable-parle).
        self.bouche_parlante = any("parle" in image for _, image in json_seq[MOUTHS])
        self.show_first_frames()

        return msg

    def show_first_frames(self):
        # Passe de poll IMMÉDIATE après construction : l'activation à t=0 (la
        # première frame) sort au premier poll. Sans ça, une frame n'apparaît
        # qu'à son premier poll temporisé — les yeux d'une piste à frame unique
        # resteraient sur l'expression PRÉCÉDENTE toute la durée de la séquence
        # (2 à 8 s de visage périmé à chaque bascule). Un seul strip.show() pour
        # les trois parties.
        for track, start_pixel, mapping in self.parts():
            self.animate_part(track, start_pixel, mapping)
        self.dessiner_bouche()
        self.strip.show()

    def parler(self, actif, duree_ms=0):
        """Didier parle (ou se tait). La bouche joue « parle » en boucle quelle que soit
        l'expression en cours ; yeux et corps restent à celle-ci. Sans nouvelle dans duree_ms, elle
        se tait seule. Redit pendant qu'il parle : l'échéance recule, la boucle continue."""
        if not actif:
            self.taire()
            return
        self.parole_depuis = TimeUtils.current_milli_time()
        self.parole_duree = duree_ms
        if self.parole is not None:
            return
        self.relire_si_modifie({})
        parle = self.sequences_name.get("parle")
        if not parle:
            if not self.parole_absente_dite:
                logging.error("pas d'expression « parle » : la bouche ne suivra pas la voix")
                self.parole_absente_dite = True
            return
        self.parole = Track.frames(parle[MOUTHS], parle[DURATION], True, self.parole_depuis)
        self.animate_part(self.parole, self.MOUTH_START, self.mouth_image_mapping)
        self.strip.show()

    def taire(self):
        """Rend la zone bouche à l'expression en cours, là où elle en est."""
        if self.parole is None:
            return
        self.parole = None
        self.dessiner_bouche()
        self.strip.show()

    def bouche_montree(self):
        """La piste affichée sur la zone bouche : la parole, sauf si l'expression parle déjà."""
        if self.parole is not None and not self.bouche_parlante:
            return self.parole
        return self.mouth

    def dessiner_bouche(self):
        """Redessine l'image courante de la bouche montrée (quand on change de piste)."""
        value = self.bouche_montree().last_value
        visual = self.get_visual(value) if value is not None else None
        if visual is not None:
            self.mouth_image_mapping.mapping(self.strip, visual.rgb, self.MOUTH_START)

    def animate_part(self, track, start_pixel, mapping: ImageMapping):
        value = track.poll(TimeUtils.current_milli_time())
        # Une piste de bouche cachée avance quand même (elle reste à l'heure), sans dessiner.
        if start_pixel == self.MOUTH_START and track is not self.bouche_montree():
            return False
        if value is not None:
            visual = self.get_visual(value)
            if visual is not None:
                mapping.mapping(self.strip, visual.rgb, start_pixel)
            return True
        return False

    def process(self):
        if not self.loop:
            if self.global_duration != 0:
                if TimeUtils.is_time(self.start_global_lime, self.global_duration):
                    self.global_duration = 0
                    self.update({FACE: DEFAULT})
            else:
                if self.start_time != 0 and TimeUtils.is_time(self.start_time, self.element_duration):
                    self.update({FACE: DEFAULT})

        # PAS de court-circuit : chaque partie doit avancer à chaque tick,
        # d'où le or bit à bit sur les trois résultats.
        change = False
        for track, start_pixel, mapping in self.parts():
            change |= self.animate_part(track, start_pixel, mapping)
        if self.parole is not None:
            if TimeUtils.is_time(self.parole_depuis, self.parole_duree):
                self.taire()
            else:
                change |= self.animate_part(self.parole, self.MOUTH_START, self.mouth_image_mapping)
        if change:
            self.strip.show()

