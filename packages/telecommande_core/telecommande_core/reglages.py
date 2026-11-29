"""Réglages de la télécommande (geste G3) : YAML + bornes dures ; refus = ReglagesError lisible
(le nœud sort en code 2). Le fichier de la machine : machines/telecommande/telecommande.yaml ;
les défauts sûrs : config/telecommande.yaml.

    ecran:
      png: chemin du PNG courant de l'écran (le pilote SIM l'écrit ; "" = pas de fichier)
    rendu_ms: période du rendu de l'écran, 100 à 500 (défaut 200 ; le battement est tiré du même tic)
    manche:
      modele: boitier (manche x / y) | faders (gauche / droite) — spec L4 décision 22 bis
      lineaire_max: plafond de vitesse linéaire en m/s, ]0 ; 0,5] (défaut 0,25)
      angulaire_max: plafond de vitesse angulaire en rad/s, ]0 ; 1,0] (défaut 1,0)

Les bornes hautes des plafonds sont les maxima du robot (`max_linear` 0,5 et `max_angular` 1,0 du
pont web, spec L4 décision 17) : aucune configuration ne les dépasse. rendu_ms s'arrête à 500 : un
rendu en retard de plus d'une seconde désarme le manche (logique.RENDU_BLOQUE_MS), la période doit
laisser de la marge sous ce seuil.
"""
import yaml

RENDU_MS_MIN, RENDU_MS_MAX, RENDU_MS_DEFAUT = 100, 500, 200
MODELES = ("boitier", "faders")
LINEAIRE_MAX, ANGULAIRE_MAX = 0.5, 1.0
MANCHE_DEFAUT = {"modele": "boitier", "lineaire_max": 0.25, "angulaire_max": 1.0}


class ReglagesError(ValueError):
    """Configuration refusée : le nœud sort en code 2."""


def _plafond(manche, cle, borne):
    valeur = manche.get(cle, MANCHE_DEFAUT[cle])
    if type(valeur) not in (int, float) or not 0 < valeur <= borne:
        raise ReglagesError(f"réglages : manche.{cle} dans ]0 ; {borne}], reçu {valeur!r}")
    return float(valeur)


def valider(brut):
    """Réglages lus -> {"ecran": {"png": str}, "rendu_ms": int, "manche": {"modele", "lineaire_max",
    "angulaire_max"}}. Clé inconnue, type faux ou borne franchie : ReglagesError."""
    if brut is None:
        brut = {}
    if not isinstance(brut, dict) or set(brut) - {"ecran", "rendu_ms", "manche"}:
        raise ReglagesError(f"réglages : clés admises ecran, rendu_ms et manche, reçu {brut!r}")
    ecran = brut.get("ecran", {})
    if not isinstance(ecran, dict) or set(ecran) - {"png"} or not isinstance(ecran.get("png", ""), str):
        raise ReglagesError(f"réglages : ecran n'admet que png (texte), reçu {ecran!r}")
    rendu = brut.get("rendu_ms", RENDU_MS_DEFAUT)
    if type(rendu) is not int or not RENDU_MS_MIN <= rendu <= RENDU_MS_MAX:
        raise ReglagesError(f"réglages : rendu_ms entre {RENDU_MS_MIN} et {RENDU_MS_MAX}, reçu {rendu!r}")
    manche = brut.get("manche", {})
    if not isinstance(manche, dict) or set(manche) - set(MANCHE_DEFAUT):
        raise ReglagesError(f"réglages : manche n'admet que {', '.join(MANCHE_DEFAUT)}, reçu {manche!r}")
    modele = manche.get("modele", MANCHE_DEFAUT["modele"])
    if modele not in MODELES:
        raise ReglagesError(f"réglages : manche.modele parmi {', '.join(MODELES)}, reçu {modele!r}")
    return {"ecran": {"png": ecran.get("png", "")}, "rendu_ms": rendu,
            "manche": {"modele": modele, "lineaire_max": _plafond(manche, "lineaire_max", LINEAIRE_MAX),
                       "angulaire_max": _plafond(manche, "angulaire_max", ANGULAIRE_MAX)}}


def charger(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            brut = yaml.safe_load(f)
    except (OSError, yaml.YAMLError) as erreur:
        raise ReglagesError(f"réglages illisibles : {chemin} ({erreur})") from None
    return valider(brut)
