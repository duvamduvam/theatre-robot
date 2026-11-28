"""Réglages de la sono (geste G3, spec L3 décision 14) : YAML + bornes dures ; refus =
ReglagesError lisible (le nœud sort en code 2).

Forme (machines/sono/sono.yaml) :
    audio:  {audios_dir: <dossier absolu>, manifeste: <fichier absolu>}
    relais: {pcf8574_adresse: 0x20, <nom>: {canal: 0..7, tenue_ms: 100..10000, actif: haut|bas}, …}
Les relais sont du CÂBLAGE : aucun relays.json. Toute clé inconnue est refusée (une faute de
frappe ne doit pas passer pour un défaut).

Le manifeste (`charger_manifeste`) est celui des medias privés, déployé par Ansible : il donne
les chemins valides et leur durée. Python + PyYAML, rien de ROS.
"""
import json
import re

import yaml

from theatre_contrats import appareils

TENUE_MIN_MS, TENUE_MAX_MS = 100, 10_000
CANAUX = range(8)                             # 8 broches d'un PCF8574
ADRESSES = (*range(0x20, 0x28), *range(0x38, 0x40))   # PCF8574, PCF8574A
ACTIFS = ("haut", "bas")
RELAIS_MAX = appareils.ORGANES_MAX - 1        # + l'organe audio
NOM_RELAIS = re.compile(r"^[a-z][a-z0-9_]*$")
NOMS_INTERDITS = ("stop", "pcf8574_adresse", "audio")


class ReglagesError(ValueError):
    """Configuration refusée : le nœud sort en code 2."""


def _yaml(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except (OSError, yaml.YAMLError) as erreur:
        raise ReglagesError(f"réglages illisibles : {chemin} ({erreur})") from None


def _entier_borne(valeur, bornes, quoi):
    if not isinstance(valeur, int) or isinstance(valeur, bool) or valeur not in bornes:
        raise ReglagesError(f"{quoi} = {valeur!r} hors bornes")
    return valeur


def _audio(brut):
    if not isinstance(brut, dict) or set(brut) != {"audios_dir", "manifeste"}:
        raise ReglagesError(f"audio : clés attendues audios_dir, manifeste ({brut!r})")
    for cle, chemin in brut.items():
        if not isinstance(chemin, str) or not chemin.startswith("/"):
            raise ReglagesError(f"audio.{cle} : chemin absolu attendu ({chemin!r})")
    return dict(brut)


def _un_relais(nom, brut):
    if not NOM_RELAIS.match(nom) or nom in NOMS_INTERDITS or len(nom) > appareils.NOM_MAX:
        raise ReglagesError(f"relais : nom refusé {nom!r}")
    if not isinstance(brut, dict) or set(brut) != {"canal", "tenue_ms", "actif"}:
        raise ReglagesError(f"relais.{nom} : clés attendues canal, tenue_ms, actif ({brut!r})")
    _entier_borne(brut["canal"], CANAUX, f"relais.{nom}.canal")
    _entier_borne(brut["tenue_ms"], range(TENUE_MIN_MS, TENUE_MAX_MS + 1), f"relais.{nom}.tenue_ms")
    if brut["actif"] not in ACTIFS:
        raise ReglagesError(f"relais.{nom}.actif = {brut['actif']!r} (haut ou bas)")
    return dict(brut)


def _relais(brut):
    if not isinstance(brut, dict) or "pcf8574_adresse" not in brut:
        raise ReglagesError(f"relais : pcf8574_adresse attendue ({brut!r})")
    sortie = {"pcf8574_adresse": _entier_borne(brut["pcf8574_adresse"], ADRESSES,
                                               "relais.pcf8574_adresse")}
    noms = [n for n in brut if n != "pcf8574_adresse"]
    if len(noms) > RELAIS_MAX:
        raise ReglagesError(f"relais : {len(noms)} déclarés, {RELAIS_MAX} au plus")
    for nom in noms:
        sortie[nom] = _un_relais(nom, brut[nom])
    canaux = [sortie[n]["canal"] for n in noms]
    if len(set(canaux)) != len(canaux):
        raise ReglagesError(f"relais : un canal partagé ({canaux})")
    return sortie


def valider(brut):
    """Le dictionnaire des réglages, validé ; lève ReglagesError."""
    if not isinstance(brut, dict) or set(brut) != {"audio", "relais"}:
        raise ReglagesError(f"réglages : clés attendues audio, relais ({sorted(brut) if isinstance(brut, dict) else brut!r})")
    return {"audio": _audio(brut["audio"]), "relais": _relais(brut["relais"])}


def charger(chemin):
    return valider(_yaml(chemin))


def charger_config(chemin):
    """La configuration de la sono, `(réglages, manifeste)` : ce que theatre_gabarit.noeud lit
    AVANT de construire le pilote, et que reçoivent la fabrique et la logique. Lève ReglagesError."""
    reglages = charger(chemin)
    return reglages, charger_manifeste(reglages["audio"]["manifeste"])


def charger_manifeste(chemin):
    """{chemin relatif: durée en ms, ou None si inconnue} du manifeste des audios privés ; lève
    ReglagesError. Fait du 28/11 : 236 des 257 entrées (des mp3) ont `duree_s: null`."""
    try:
        with open(chemin, encoding="utf-8") as f:
            brut = json.load(f)
    except (OSError, ValueError) as erreur:
        raise ReglagesError(f"manifeste illisible : {chemin} ({erreur})") from None
    if not isinstance(brut, dict) or brut.get("version") != 1 or not isinstance(brut.get("audios"), dict):
        raise ReglagesError(f"manifeste : version 1 et « audios » attendus ({chemin})")
    durees = {}
    for nom, entree in brut["audios"].items():
        if not isinstance(entree, dict) or "duree_s" not in entree:
            raise ReglagesError(f"manifeste : entrée illisible pour {nom!r}")
        duree = entree["duree_s"]
        if duree is None:
            durees[nom] = None
            continue
        if not isinstance(duree, (int, float)) or isinstance(duree, bool) or duree < 0:
            raise ReglagesError(f"manifeste : durée illisible pour {nom!r}")
        durees[nom] = int(round(duree * 1000))
    return durees
