"""Pilote écran du matériel (spec L4 §13.2, décision 52) : la vue dessinée par `ecran.rendre` en
480 × 320, agrandie à la taille du framebuffer, convertie en RGB565 petit-boutiste et copiée d'un
bloc dans `ecran.fb` — le HDMI du Pi `c` (`vc4drmfb`, 720 × 480, 16 bits). Code de l'essai d'écran du
02/12 (26 images/s, rendu compris : §13.0 fait 2), sans sa branche 32 bits, jamais mesurée.

Santé : `absent` (chemin vide ou introuvable), `erreur` (géométrie autre que 16 bits au rapport 3:2,
ouverture ou écriture qui échoue), `ok`. Jamais d'exception ni d'attente (décision 45) : hors `ok`,
rien n'est écrit et l'ouverture est retentée une fois par seconde ; la logique ne compte pas ce rendu
(décision 48 : « écran figé »). Ce qu'il ne voit pas : un câble HDMI débranché ou une dalle éteinte,
le framebuffer existe toujours. numpy est importé À L'APPEL (décision 44).
"""
import os
import pathlib
import time

from theatre_gabarit.pilotes import ABSENT, ERREUR, OK

from telecommande_core import ecran

SYSFS = pathlib.Path("/sys/class/graphics")
ESSAI_S = 1.0               # périphérique absent ou perdu : un nouvel essai d'ouverture par seconde


def geometrie(chemin):
    """(largeur, hauteur, bits par pixel, pas en octets) lus dans SYSFS/<fbN>/ ; OSError, ValueError."""
    dossier = SYSFS / pathlib.Path(chemin).name
    largeur, hauteur = (int(v) for v in (dossier / "virtual_size").read_text().split(","))
    bpp = int((dossier / "bits_per_pixel").read_text())
    pas = int((dossier / "stride").read_text()) if (dossier / "stride").exists() else largeur * bpp // 8
    return largeur, hauteur, bpp, pas


def convertir(image, largeur, hauteur, pas):
    """Image Pillow -> octets du framebuffer 16 bits : agrandie, RGB565 petit-boutiste, lignes
    complétées jusqu'au pas."""
    import numpy as np
    if image.size != (largeur, hauteur):
        image = image.resize((largeur, hauteur))
    rgb = np.asarray(image.convert("RGB"), dtype=np.uint16)
    pixels = ((rgb[..., 0] >> 3) << 11) | ((rgb[..., 1] >> 2) << 5) | (rgb[..., 2] >> 3)
    lignes = pixels.astype("<u2").tobytes()
    octets = largeur * 2
    if pas == octets:
        return lignes
    bourre = b"\0" * (pas - octets)
    return b"".join(lignes[i:i + octets] + bourre for i in range(0, len(lignes), octets))


class EcranFb:
    def __init__(self, horloge=time.monotonic):
        self.horloge = horloge
        self.chemin = ""
        self._f, self._geo, self._sante, self._essai = None, None, ABSENT, None

    def preparer(self, config):
        self.chemin = config["ecran"]["fb"]
        self._ouvrir()

    def _ouvrir(self):
        self._essai = self.horloge()
        if not self.chemin or not os.path.exists(self.chemin):
            self._sante = ABSENT
            return
        try:
            largeur, hauteur, bpp, pas = geometrie(self.chemin)
            if bpp != 16 or largeur * 2 != hauteur * 3:      # 720 × 480 attendu (cmdline_txt de machine.yml)
                self._sante = ERREUR
                return
            self._f = open(self.chemin, "r+b", buffering=0)
        except (OSError, ValueError):
            self._sante = ERREUR
            return
        self._geo, self._sante = (largeur, hauteur, pas), OK

    def montrer(self, image):
        """Copie une image Pillow (480 × 320) ; `afficher` et calibrer.py passent par ici."""
        if self._f is None:
            if self.horloge() - self._essai < ESSAI_S:
                return
            self._ouvrir()
            if self._f is None:
                return
        donnees = convertir(image, *self._geo)
        try:
            self._f.seek(0)
            self._f.write(donnees)
        except (OSError, ValueError):                       # ValueError : fichier fermé sous nos pieds
            self._sante = ERREUR
            self._fermer()
            return
        self._sante = OK

    def afficher(self, vue):
        """Chaque rendu est écrit, même identique au précédent (la logique compte les rendus)."""
        if self._f is not None or self.horloge() - self._essai >= ESSAI_S:
            self.montrer(ecran.rendre(vue))

    def _fermer(self):
        try:
            self._f.close()
        except (OSError, ValueError):
            pass
        self._f, self._essai = None, self.horloge()

    def figer(self, ms):
        """Figer l'écran est une épreuve de sim : ignoré sur le matériel (spec L4 décision 49)."""

    def sante(self):
        return self._sante
