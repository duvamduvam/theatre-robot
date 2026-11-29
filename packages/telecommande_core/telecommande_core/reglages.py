"""Réglages de la télécommande (geste G3) : YAML + bornes dures ; refus = ReglagesError lisible
(le nœud sort en code 2). Le fichier de la machine : machines/telecommande/telecommande.yaml ;
les défauts sûrs : config/telecommande.yaml.

    ecran:
      png: chemin du PNG courant de l'écran (le pilote SIM l'écrit ; "" = pas de fichier)
    rendu_ms: période du rendu de l'écran, 100 à 1000 (défaut 200 ; le battement est tiré du même tic)
"""
import yaml

RENDU_MS_MIN, RENDU_MS_MAX, RENDU_MS_DEFAUT = 100, 1000, 200


class ReglagesError(ValueError):
    """Configuration refusée : le nœud sort en code 2."""


def valider(brut):
    """Réglages lus -> {"ecran": {"png": str}, "rendu_ms": int}. Clé inconnue, type faux ou borne
    franchie : ReglagesError."""
    if brut is None:
        brut = {}
    if not isinstance(brut, dict) or set(brut) - {"ecran", "rendu_ms"}:
        raise ReglagesError(f"réglages : clés admises ecran et rendu_ms, reçu {brut!r}")
    ecran = brut.get("ecran", {})
    if not isinstance(ecran, dict) or set(ecran) - {"png"} or not isinstance(ecran.get("png", ""), str):
        raise ReglagesError(f"réglages : ecran n'admet que png (texte), reçu {ecran!r}")
    rendu = brut.get("rendu_ms", RENDU_MS_DEFAUT)
    if type(rendu) is not int or not RENDU_MS_MIN <= rendu <= RENDU_MS_MAX:
        raise ReglagesError(f"réglages : rendu_ms entre {RENDU_MS_MIN} et {RENDU_MS_MAX}, reçu {rendu!r}")
    return {"ecran": {"png": ecran.get("png", "")}, "rendu_ms": rendu}


def charger(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            brut = yaml.safe_load(f)
    except (OSError, yaml.YAMLError) as erreur:
        raise ReglagesError(f"réglages illisibles : {chemin} ({erreur})") from None
    return valider(brut)
