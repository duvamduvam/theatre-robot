"""Pilote `materiel` de la sono (geste G5, spec L3 décisions 15-17). Importe ses bibliothèques
À L'APPEL (le module s'importe sur le PC). Matériel absent : santé `absent`, jamais d'exception
(le nœud reste vivant, diagnostics ERROR).

- audio : un sous-processus par lecture sur la sortie ALSA par défaut (`/etc/asound.conf` de la
  machine, alias par NOM de carte) — `mpg123 -q` pour .mp3, `aplay -q` pour .wav (essai borné de
  ros-jazzy-sound-play du 28/11 : non retenu, README § Pilotes). Fin = sortie du processus ;
  `arreter` = SIGTERM puis SIGKILL à 300 ms. Aucune carte son (/proc/asound/cards) -> `absent` ;
  lecteur introuvable ou lecture sortie en erreur -> `erreur` jusqu'à la lecture suivante.
- relais : PCF8574 (adafruit-circuitpython-pcf8574, robot en 0x21), adresse et polarité lues
  dans les réglages ; carte absente -> `absent` ; écriture qui échoue -> `erreur`.
"""
import os
import subprocess

from theatre_gabarit.pilotes import ABSENT, ERREUR, OK

from sono_core.pilotes.base import Pilotes

LECTEURS = {".mp3": ("mpg123", "-q"), ".wav": ("aplay", "-q")}
DELAI_SIGKILL_S = 0.3
CARTES = "/proc/asound/cards"


def carte_presente(chemin=CARTES):
    try:
        with open(chemin, encoding="utf-8") as f:
            contenu = f.read()
    except OSError:
        return False
    return bool(contenu.strip()) and "no soundcards" not in contenu


class AudioMateriel:
    def __init__(self, cartes=CARTES):
        self.cartes = cartes
        self.audios_dir = ""
        self.proc = None
        self.en_erreur = False
        self.arrete = False

    def preparer(self, reglages, manifeste):
        self.audios_dir = reglages["audio"]["audios_dir"]

    def _chemin(self, chemin):
        return os.path.join(self.audios_dir, chemin)

    def disponible(self, chemin):
        return os.path.isfile(self._chemin(chemin))

    def jouer(self, chemin):
        lecteur = LECTEURS.get(os.path.splitext(chemin)[1].lower())
        self.en_erreur, self.arrete = False, False
        try:
            self.proc = subprocess.Popen([*lecteur, self._chemin(chemin)], stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, TypeError):      # lecteur introuvable ; extension sans lecteur
            self.proc, self.en_erreur = None, True

    def arreter(self):
        proc, self.arrete = self.proc, True
        if proc is None or proc.poll() is not None:
            return
        proc.terminate()
        try:
            proc.wait(DELAI_SIGKILL_S)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()

    def en_cours(self):
        if self.proc is None:
            return False
        code = self.proc.poll()
        if code is None:
            return True
        if code != 0 and not self.arrete:     # sortie en erreur, pas notre SIGTERM
            self.en_erreur = True
        return False

    def sante(self):
        if not carte_presente(self.cartes):
            return ABSENT
        return ERREUR if self.en_erreur else OK


def ouvrir_pcf8574(adresse):
    import adafruit_pcf8574
    import board
    return adafruit_pcf8574.PCF8574(board.I2C(), address=adresse)


class RelaisMateriel:
    def __init__(self, ouvrir=ouvrir_pcf8574):
        self.ouvrir = ouvrir
        self.pcf = None
        self.actif_haut = {}
        self.en_erreur = False

    def preparer(self, reglages, manifeste):
        relais = reglages["relais"]
        self.actif_haut = {c["canal"]: c["actif"] == "haut"
                           for n, c in relais.items() if n != "pcf8574_adresse"}
        try:
            self.pcf = self.ouvrir(relais["pcf8574_adresse"])
        except Exception:  # noqa: BLE001 — ImportError, ValueError (pas de carte), OSError… : absent
            self.pcf = None

    def ecrire(self, canal, actif):
        if self.pcf is None:
            return
        try:
            haut = self.actif_haut.get(canal, True)
            self.pcf.write_pin(canal, actif if haut else not actif)
            self.en_erreur = False
        except Exception:  # noqa: BLE001 — bus I2C en défaut : organe en erreur, nœud vivant
            self.en_erreur = True

    def sante(self):
        if self.pcf is None:
            return ABSENT
        return ERREUR if self.en_erreur else OK


def fabrique(config):
    """`config` = (réglages, manifeste), lue par theatre_gabarit.noeud avant le pilote."""
    pilotes = Pilotes(AudioMateriel(), RelaisMateriel())
    pilotes.preparer(*config)
    return pilotes
