"""Audio manager action.

Responsibilities:
 - keep track of the current audio being played and its metadata (duration, background flag);
 - map high-level bus messages to JSON-defined audio sequences;
 - apply volume changes/fades through ALSA (`amixer`);
 - ensure the audio library playlists/index stay in sync with the filesystem.
"""

# pip3 install sound-player
# https://github.com/Krozark/sound-player/blob/master/example.py
import glob
import json
import logging
import os
import subprocess
import threading
import time
from _decimal import Decimal, ROUND_DOWN
from os.path import exists

from dadou_utils_ros.audios.sound_object import SoundObject
from dadou_utils_ros.misc import Misc
from dadou_utils_ros.utils.time_utils import TimeUtils
from didier_core.robot_static import AUDIO_DEVICE_ID, DEFAULT_VOLUME_LEVEL, TIME, JSON_AUDIOS_DATAS, \
    BACKGROUND
from theatre_contrats.organs import AUDIO, FACE
from theatre_contrats.topics import EXPRESSION
from theatre_contrats.keys import KEY, STOP, NAME, DURATION
from didier_core.robot_static import AUDIOS_DIRECTORY, JSON_AUDIOS
from didier_core.actions.abstract_json_actions import AbstractJsonActions

#TODO check : https://maelfabien.github.io/machinelearning/Speech8/#iv2a-noise-reduction

VOLUME_COMMAND = "amixer cset numid={} {}%"
# Fondu d'un STOP : de volume_default à 40 % de celui-ci, puis coupure. Avec le tick de 50 ms, le son
# est éteint en moins d'une demi-seconde (borne du lot B2a : 1 s).
FONDU_S = 0.4
FONDU_BAISSE = 0.6


class AudioManager(AbstractJsonActions):

    # Constantes (immuables) : restent au niveau classe.
    silence = "audios/silence.wav"
    new_play_timeout = 2000

    def __init__(self, config, json_manager):
        super().__init__(config=config, json_manager=json_manager, json_file=config[JSON_AUDIOS], action_type=AUDIO)
        # État par instance (était au niveau classe = partagé, piège Python ;
        # playlist=[] surtout, mutable partagé entre toutes les instances).
        self.playlist = []
        self.current_audio = None
        self.current_audio_name = None
        self.start_time = 0
        # Sons de fond recouverts par un autre : gardés pour qu'un STOP les atteigne.
        self.sons_de_fond = []
        self.fondu_debut = 0
        self.stopping = False
        self.config = config
        self.json_manager = json_manager
        # `audios-data.json` stores metadata (duration/background flag) computed offline.
        self.recorded_audio_data = self.json_manager.open_json(self.config[JSON_AUDIOS_DATAS])

        self.volume_default = config[DEFAULT_VOLUME_LEVEL]
        self.volume_regle = None    # dernier volume passé à amixer
        self.amixer = None
        self.change_volume(self.volume_default)

    def index_audios(self):
        """Scan the audio directory and reconcile metadata (add/remove entries)."""
        audio_datas = []
        for subdir, dirs, files in os.walk(self.config[AUDIOS_DIRECTORY]):
            files.sort()
            for file in files:
                if ".wav" in file or ".mp3" in file:
                    path = os.path.join(subdir, file)
                    path = path.replace(self.config[AUDIOS_DIRECTORY], "")
                    audio_datas.append(path)

        #delete values not in audio directories
        to_delete = []
        for record_key, record_value in self.recorded_audio_data.items():
            if record_key not in audio_datas:
                logging.info("remove audio key {}".format(record_key))
                to_delete.append(record_key)

        for delete in to_delete:
            self.recorded_audio_data.pop(delete)

        #add new audio to file
        for audio_path in audio_datas:
            if not audio_path in self.recorded_audio_data:
                duration = SoundObject.get_duration(self.config[AUDIOS_DIRECTORY]+"/"+audio_path)
                logging.info("new audio {} with duration {}".format(audio_path, duration))
                self.recorded_audio_data[audio_path] = {DURATION: float(duration)}

        self.json_manager.write_json(self.recorded_audio_data, self.config[JSON_AUDIOS_DATAS])

    def get_audio_length(self):
        if self.current_audio_name and self.current_audio_name in self.recorded_audio_data:
            return self.recorded_audio_data[self.current_audio_name][DURATION]

    def is_background_sound(self):
        if (self.current_audio_name and self.current_audio_name in self.recorded_audio_data
                and BACKGROUND in self.recorded_audio_data[self.current_audio_name]):
            return self.recorded_audio_data[self.current_audio_name][BACKGROUND]

    def play_sound(self, audio):
        if exists(self.config[AUDIOS_DIRECTORY]+audio):
            if self.current_audio_name and audio in self.current_audio_name and not self.stopping \
                    and not TimeUtils.is_time(self.start_time, self.new_play_timeout):
                return False
            if self.stopping:
                self.stop_sound()       # le STOP en plein fondu se termine ici ; le nouveau son joue
            if self.current_audio:
                if self.is_background_sound():
                    self.sons_de_fond = [s for s in self.sons_de_fond + [self.current_audio] if s.en_cours()]
                else:
                    self.current_audio.stop()

            self.change_volume(self.volume_default)

            self.current_audio_name = audio
            self.current_audio = SoundObject(self.config[AUDIOS_DIRECTORY]+audio, duration=self.get_audio_length())
            self.current_audio.play(self.is_background_sound())
            self.start_time = TimeUtils.current_milli_time()

            return True
        else:
            logging.error("audio {} don't exist".format(self.config[AUDIOS_DIRECTORY]+audio))
            return False

    def stop_sound(self):
        if self.current_audio:
            logging.info("stop sound")
            for son in [self.current_audio] + self.sons_de_fond:
                son.stop()
            self.sons_de_fond = []
            self.current_audio_name = ""
        self.stopping = False
        self.change_volume(self.volume_default)

    def stop_sound_fondu(self):
        """STOP : arme le fondu, que process() mène jusqu'à la coupure. Un second STOP ne le relance
        pas. Horloge monotone : un recul de l'heure système ne doit pas retenir la coupure."""
        if self.stopping or not self.current_audio:
            return
        if any(son.en_cours() for son in [self.current_audio] + self.sons_de_fond):
            self.stopping = True
            self.fondu_debut = time.monotonic()

    def change_volume(self, volume):
        self.volume = volume
        self.regler_volume()

    def regler_volume(self):
        """Passe `volume` à amixer s'il a changé, un seul amixer à la fois et sans l'attendre : lancés
        ensemble, ils pouvaient finir dans le désordre et laisser le volume bas. process() rappelle tant
        qu'un amixer est lancé. Refusé (code non nul) : le prochain son réessaie, pas chaque tick."""
        if self.amixer is not None and self.amixer.poll() is None:
            return
        refuse = self.amixer is not None and self.amixer.returncode != 0
        self.amixer = None
        if self.volume == self.volume_regle:
            if refuse:
                # Avertissement, pas erreur : la sim et la CI n'ont pas de carte son.
                logging.warning("volume {} refusé par amixer".format(self.volume))
                self.volume_regle = None
            return
        self.volume_regle = self.volume
        commande = VOLUME_COMMAND.format(self.config[AUDIO_DEVICE_ID], self.volume)
        logging.info("change sound : {}".format(commande))
        try:
            self.amixer = subprocess.Popen(commande.split(), stdout=subprocess.DEVNULL)
        except OSError as e:
            logging.error("volume non réglé : {}".format(e))

    def process(self):
        if self.stopping:
            avance = (time.monotonic() - self.fondu_debut) / FONDU_S
            if avance >= 1:
                self.stop_sound()
            else:
                self.change_volume(round(self.volume_default * (1 - FONDU_BAISSE * avance)))
        if self.amixer is not None:
            self.regler_volume()

    def update(self, msg):
        #TODO improve this part
        if msg and KEY in msg and msg[KEY] in self.sequences_key:
            logging.debug("number of thread : {}".format(threading.active_count()))
            audio_param = self.sequences_key[msg[KEY]]
            if audio_param:
                if audio_param and NAME in audio_param and audio_param[NAME] == STOP:
                    self.stop_sound()
                    logging.info("stop sound")
                    return
                if audio_param == self.current_audio_name and self.current_audio and self.current_audio.is_playing():
                    logging.debug("already playing {}".format(self.current_audio_name))
                    return
                else:
                    path = self.config[AUDIOS_DIRECTORY] + audio_param[NAME]
                    if not Misc.is_audio(path):
                        logging.error("{} is not audio file".format(path))
                        return
                    self.current_audio_name = audio_param[NAME]
                    self.play_sound(audio_param[NAME])

                    if EXPRESSION in audio_param:
                        face = audio_param[EXPRESSION]
                        duration = self.current_audio.duration * 1000
                        msg[DURATION] = duration
                        # La propagation expression->visage passait par GlobalReceiver (legacy) ;
                        # non câblée en mode ROS, il faudra un publisher face dans audio_node.
                        logging.warning("expression '{}' non propagée vers le visage (non câblé)".format(face))

        if msg and AUDIO in msg:
            if msg[AUDIO] == STOP:
                self.stop_sound_fondu()
                return
            if self.play_sound(msg[AUDIO]):
                self.current_audio_name = msg[AUDIO]
                if FACE in msg:
                    duration = self.current_audio.duration * 1000
                    msg[DURATION] = duration

        return msg

