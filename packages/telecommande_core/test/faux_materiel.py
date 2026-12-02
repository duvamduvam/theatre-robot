"""Périphériques FACTICES des pilotes matériels (spec L4 décision 49) : un framebuffer (un fichier et
son dossier sysfs) et un module `evdev` minimal. Le toucher factice passe par un vrai tube : `select`
le dit prêt seulement quand il a émis, comme le noyau."""
import os
import types

# Les coins bruts mesurés le 02/12 (spec L4 §13.0 fait 3).
COINS = {"haut_gauche": (427, 599), "haut_droite": (3764, 507), "bas_droite": (3752, 3572),
         "bas_gauche": (378, 3345)}
# (type, code, valeur, heure noyau en s) : ABS_X, ABS_Y, BTN_TOUCH 1, SYN_REPORT.
APPUI_HAUT_GAUCHE = [(3, 0, 427, 0.0), (3, 1, 599, 0.0), (1, 330, 1, 0.0), (0, 0, 0, 0.0)]


def framebuffer(dossier, taille="720,480", bpp="16", pas="1440"):
    """(chemin du framebuffer factice, dossier sysfs) ; `pas` None : pas de fichier `stride`."""
    fb = dossier / "fb0"
    fb.write_bytes(b"")
    sysfs = dossier / "sys"
    (sysfs / "fb0").mkdir(parents=True)
    (sysfs / "fb0" / "virtual_size").write_text(taille + "\n")
    (sysfs / "fb0" / "bits_per_pixel").write_text(bpp + "\n")
    if pas is not None:
        (sysfs / "fb0" / "stride").write_text(pas + "\n")
    return fb, sysfs


class Toucher:
    """Un toucher branché : `emettre` des (type, code, valeur, heure), `debrancher` (la lecture lève ENODEV)."""

    def __init__(self):
        self.fd, self._ecrit = os.pipe()
        os.set_blocking(self.fd, False)
        self._file, self.branche, self.ouvert = [], True, True

    def emettre(self, evenements):
        self._file += [types.SimpleNamespace(type=t, code=c, value=v, timestamp=lambda s=s: s)
                       for t, c, v, s in evenements]
        os.write(self._ecrit, b"!")

    def debrancher(self):
        self.branche = False
        os.write(self._ecrit, b"!")

    def read(self):
        if not self.branche:
            raise OSError(19, "No such device")
        while True:
            try:
                os.read(self.fd, 4096)
            except BlockingIOError:
                break
        evenements, self._file = self._file, []
        return evenements

    def close(self):
        self.ouvert = False


def evdev(peripheriques):
    """Un module `evdev` : InputDevice(chemin) rend le Toucher de `peripheriques`, sinon FileNotFoundError."""
    def ouvrir(chemin):
        if chemin not in peripheriques or not peripheriques[chemin].branche:
            raise FileNotFoundError(2, "No such file or directory", chemin)
        return peripheriques[chemin]
    return types.SimpleNamespace(InputDevice=ouvrir)
