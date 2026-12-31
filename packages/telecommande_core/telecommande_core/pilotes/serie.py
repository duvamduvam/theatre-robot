"""Pilotes série de la télécommande (spec L4 §13.4 et §13.5, décisions 45, 54 à 57) : le lecteur de port,
et les deux pilotes qui s'en servent, le manche à faders (c-2) et le gant (c-4).

Le chemin roues commence ici : une position rendue part en Twist au tic suivant. Trois défauts sont
pires qu'une panne franche, et chacun a son test et son mutant :
- **répéter une vieille position** quand le port se tait : « manche muet » (logique.py) ne verrait plus
  rien. `lire()` ne rend QUE les trames lues à cet appel ; port muet = liste vide ;
- **prendre du retard** : à 50 trames par seconde pour 20 tics, un `lire` qui ne vide pas le port
  accumulerait 30 trames de retard par seconde sans jamais être muet. `lire()` vide TOUT ce que le
  noyau tient, la plus récente en dernier ;
- **bloquer le tic** : l'ouverture d'un port USB malade peut retenir `open` plusieurs secondes (le
  pilote cdc-acm du noyau échange avec le Pico à l'ouverture). Elle se fait dans un FIL à part, une
  fois par seconde au plus ; le tic ne fait que regarder si elle a abouti. Lecture à `timeout=0`.

Rien n'est jamais écrit sur le port (décision 45) : le firmware des faders n'expose qu'un port de
DONNÉES, sans console (boot.py), donc aucun octet ne pourrait arrêter son code.py — et le pilote n'en
envoie aucun. pyserial lève DTR à l'ouverture (le noyau aussi) : c'est ce qui dit au firmware qu'un
lecteur est là (il n'émet qu'alors, rien ne s'entasse sans lecteur). Le débit n'est jamais 1 200 bauds :
c'est la « touche » qui ramène un RP2040 sous son chargeur.

Santé du manche et du gant : `absent` (chemin vide, port introuvable ou perdu), `erreur` (port ouvert,
aucune trame valide depuis ERREUR_S : mauvais firmware, bruit), `ok`. pyserial est importé À L'APPEL
(décision 44).

Le gant (décision 57) n'est PAS sur le chemin roues : on ne conduit pas au gant. Il rend une action par
FRONT MONTANT d'une touche de sa table, `stop` en tête ; une touche tenue au branchement n'envoie rien.
Muet, il ne désarme rien et n'empêche pas d'armer : c'est la logique qui l'ignore, rien ici.
"""
import threading
import time

from theatre_gabarit.pilotes import ABSENT, ERREUR, OK

from telecommande_core.pilotes.table_gant import TableGant
from telecommande_core.pilotes.trames import AXE_MAX, TOUCHES_GANT, decode_frame, decode_gant

BAUDS = 115200          # sans effet sur de l'USB CDC ; surtout pas 1 200 (retour au chargeur du RP2040)
LIGNE_MAX = 256         # décision 45 : tampon de ligne borné ; au-delà, ce qui traîne est jeté
LECTURE = 4096
LECTURES_MAX = 64       # 256 Kio par tic au plus : 500 fois le débit du firmware, la boucle reste finie
ESSAI_S = 1.0           # décision 45 : nouvel essai d'ouverture une fois par seconde
ERREUR_S = 1.0          # décision 55 : port ouvert, aucune trame valide depuis 1 s


def _fermer(port):
    """Fermer peut attendre le Pico autant qu'ouvrir : jamais dans le fil du tic."""
    def fermer():
        try:
            port.close()
        except OSError:
            pass
    threading.Thread(target=fermer, daemon=True).start()


class LecteurSerie:
    """Un port série en lecture seule : `lignes()` rend les lignes complètes arrivées depuis l'appel
    précédent, toutes, dans l'ordre. Jamais d'exception, jamais d'attente."""

    def __init__(self, horloge=time.monotonic):
        self.horloge = horloge
        self.chemin = ""
        self.ouvert_t = None                    # heure de l'ouverture du port en service
        self._port, self._pret, self._fil = None, None, None
        self._essai, self._tampon = None, bytearray()

    def preparer(self, chemin):
        self.chemin = chemin
        self._essayer()

    def _essayer(self):
        """Lance l'ouverture dans un fil, si aucune n'est en cours et la dernière date d'ESSAI_S."""
        if not self.chemin or self._fil is not None:
            return
        if self._essai is not None and self.horloge() - self._essai < ESSAI_S:
            return
        self._essai = self.horloge()
        self._fil = threading.Thread(target=self._ouvrir, daemon=True)
        self._fil.start()

    def _ouvrir(self):
        """Dans le fil d'ouverture. Rien n'est écrit : ni octet, ni réglage de débit à 1 200."""
        import serial
        port = serial.Serial()
        port.port, port.baudrate, port.timeout, port.exclusive = self.chemin, BAUDS, 0, True
        try:
            port.open()
        except (OSError, ValueError):           # SerialException hérite d'OSError
            return
        self._pret = port

    def _adopter(self):
        """Le tic récupère le port ouvert par le fil, s'il a fini ; sinon relance un essai."""
        if self._fil is not None and not self._fil.is_alive():
            self._fil = None
            self._port, self._pret = self._pret, None
            if self._port is not None:
                self.ouvert_t, self._tampon = self.horloge(), bytearray()
        if self._port is None:
            self._essayer()

    def lignes(self):
        if self._port is None:
            self._adopter()
        if self._port is None:
            return []
        try:
            for _ in range(LECTURES_MAX):
                morceau = self._port.read(LECTURE)
                if not morceau:
                    break
                self._tampon += morceau
        except OSError:                         # débranché : EIO, ENODEV
            _fermer(self._port)
            self._port, self.ouvert_t, self._essai = None, None, self.horloge()
            return []
        *lignes, reste = bytes(self._tampon).split(b"\n")
        self._tampon = bytearray(reste if len(reste) <= LIGNE_MAX else b"")
        return lignes

    def ouvert(self):
        return self._port is not None


class _PiloteSerie:
    """Ce que le manche et le gant partagent : un lecteur de port, l'heure de la dernière trame valide,
    la santé qui s'en déduit (décisions 55 et 57 : « santé comme le manche »)."""

    def __init__(self, horloge=time.monotonic):
        self.horloge = horloge
        self.lecteur = LecteurSerie(horloge)
        self.valide_t = None                    # heure de la dernière trame valide ; None : aucune encore

    def sante(self):
        if not self.lecteur.ouvert():
            return ABSENT
        dernier = max(self.lecteur.ouvert_t, self.valide_t or self.lecteur.ouvert_t)
        return ERREUR if self.horloge() - dernier > ERREUR_S else OK


class MancheFaders(_PiloteSerie):
    """Le manche du modèle `faders` : chaque trame valide -> (gauche, droite) en [-1, 1], centre et zone
    morte des réglages appliqués ici (décision 54 : un seul endroit, réglable sans reflasher)."""

    def __init__(self, horloge=time.monotonic):
        super().__init__(horloge)
        self.centre, self.zone_morte = None, None
        self._seq = None                        # numéro de la dernière trame comptée

    def preparer(self, config):
        manche = config["manche"]
        self.centre, self.zone_morte = manche["centre"], manche["zone_morte"]
        self.lecteur.preparer(manche["port"])

    def lire_bruts(self):
        """[(gauche, droite)] bruts des trames valides, -1 000 à +1 000 ; `lire` et calibrer.py passent
        par ici. Une trame refusée (CRC, borne, coupée) ne compte pas, et ne date rien ; une trame RÉPÉTÉE
        (même `seq` que la précédente : le Pico numérote chaque lecture) non plus, sinon une position figée
        garderait le manche vivant."""
        bruts = []
        for ligne in self.lecteur.lignes():
            trame = decode_frame(ligne)
            if trame is not None and trame.seq != self._seq:
                self._seq = trame.seq
                bruts.append((trame.x, trame.y))
        if bruts:
            self.valide_t = self.horloge()
        return bruts

    def lire(self):
        return [tuple(self.convertir(brut, centre) for brut, centre in zip(paire, self.centre))
                for paire in self.lire_bruts()]

    def convertir(self, brut, centre):
        """Décision 55 : la demi-course retenue est le côté COURT, pour que les deux sens atteignent la
        pleine échelle. La zone morte est en BRUT autour du centre mesuré, AVANT la mise à l'échelle :
        c'est l'unité où `calibrer.py faders` la mesure (plus grand écart au repère + 50) ; comptée
        après l'échelle, un centre excentré l'aurait rétrécie (relecture adverse de c-2). Au-delà, la
        sortie repart de 0 jusqu'à ±1 en butée du côté court, en millièmes entiers (comme la trame)."""
        ecart, course = brut - centre, AXE_MAX - abs(centre)
        if abs(ecart) <= self.zone_morte:
            return 0.0
        sortie = min(AXE_MAX, (abs(ecart) - self.zone_morte) * AXE_MAX // (course - self.zone_morte))
        return (sortie if ecart > 0 else -sortie) / AXE_MAX

    def injecter(self, a, b):
        """Une position d'essai n'a de sens qu'en sim : ignorée sur le matériel (spec L4 décision 49)."""


class Gant(_PiloteSerie, TableGant):
    """Le gant (décision 57) : la trame `G;seq;masque;crc8` -> les actions de `gant.touches` dont la
    touche vient d'être ENFONCÉE, `stop` en tête. Aucune `injecter` : le protocole du gant n'en a pas."""

    def __init__(self, horloge=time.monotonic):
        _PiloteSerie.__init__(self, horloge)
        TableGant.__init__(self)
        self._masque = None                     # état des touches à la dernière trame valide ; None : aucun

    def preparer(self, config):
        gant = config["gant"]
        self.charger(gant)
        self.lecteur.preparer(gant["port"])

    def lire_fronts(self):
        """Les numéros (0 à 11) des touches passées de relâchée à enfoncée, trame après trame ; `lire`,
        la réassignation à l'écran (décision 79) et calibrer.py passent par ici. La première trame valide après une ouverture du port ne fait que
        poser l'état : une touche tenue au branchement n'envoie rien. Une trame refusée ne compte pas,
        ne date rien, et ne change pas l'état d'où se lisent les fronts."""
        lignes = self.lecteur.lignes()
        if not self.lecteur.ouvert():           # port perdu ou pas encore ouvert : la réouverture repart de rien
            self._masque = None
        fronts = []
        for ligne in lignes:
            masque = decode_gant(ligne)
            if masque is None:
                continue
            self.valide_t = self.horloge()
            if self._masque is not None:
                fronts += [n for n in range(TOUCHES_GANT) if masque & ~self._masque & (1 << n)]
            self._masque = masque
        return fronts

    def tenues(self):
        """Les numéros des touches enfoncées à la dernière trame valide ; aucun sans port."""
        return [n for n in range(TOUCHES_GANT) if (self._masque or 0) & (1 << n)]

    def lire(self):
        """Une action par front montant d'une touche de la table (hors table : ignorée) ; `stop` EN TÊTE
        de ce qui arrive au même tic, pour que rien ne passe avant lui (décision 57)."""
        table = {n: action for action, n in self.touches.items()}
        actions = [table[n] for n in self.lire_fronts() if n in table]
        return sorted(actions, key=lambda action: action != "stop")
