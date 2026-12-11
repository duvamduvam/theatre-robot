"""Gardiens du banc (F1, 25/11, spec §4) : un gardien qui parle rend l'épreuve INVALIDE, jamais
rouge. On ne met plus la sim en pause (la pause figeait les horloges : faux rouges) : l'épreuve
est abandonnée, le PC refroidit, elle est rejouée.

Pauses de chaleur (06/12, décision de David après une nuit perdue : partie à 73 °C, 88 °C pendant
`namespace`, tout le reste sauté) : jamais d'impasse, on attend et on reprend. Une seule valeur de
« froid », 70 °C (60 °C au départ était hors de portée au repos : 68-74 °C relevés le 06/12) : la 1re
épreuve ne part pas au-dessus ; entre deux épreuves, au-dessus de 80 °C, la sim est arrêtée et le PC
attendu sous 70 °C ; un rejeu attend aussi sous 70 °C. Chaque attente est plafonnée à 20 min.

Régime sobre (06/12, décision de David : prévenir plutôt que réagir) : relevé toutes les secondes
(T76 : 5 s laissaient passer un saut de moins de 85 à 88 °C), profil `balanced` fixe (plus de bascule
vers `performance`), courbe forte des ventilateurs pendant la fumée (banc.Ventilateurs). Les pauses
restent en filet de secours.
"""
CHAUD_C = 85.0          # paquet CPU : l'épreuve en cours est abandonnée
FRAIS_C = 70.0          # départ, pauses et rejeux : on repart sous ce seuil (rejeu : 80 °C jusqu'au 06/12)
ENTRE_C = 80.0          # entre deux épreuves : au-dessus, pause jusqu'à FRAIS_C
ARRET_C = 88.0          # arrêt immédiat de toute la fumée : jamais au-delà de 90 °C (règle de David)
ATTENTE_FRAIS_S = 20 * 60
PERIODE_S = 1           # interrogation des gardiens pendant une épreuve (5 s jusqu'au 06/12, T76)
REJEUX_MAX = 2
RTF_MIN = 0.8
ATTENTE_RTF_S = 120     # une seconde sonde 2 min après une première sous le seuil
NON_REJOUABLES = ("hors ligne", "temps réel", "panne réseau", "page scène")   # rejouer n'y changerait rien
PART_PAUSES_MAX = 0.10  # bilan : au-delà de 10 % de la durée passés à refroidir, « à surveiller »


class Arret(Exception):
    """Arrêt immédiat de TOUTE la fumée (88 °C, domaine ROS ≠ 43) : sim arrêtée, page écrite."""


def chaleur(temperature):
    """None (sain), « chaud » (≥ 85 °C) ou « arret » (≥ 88 °C) ; sans thermomètre : sain."""
    if temperature is None:
        return None
    if temperature >= ARRET_C:
        return "arret"
    return "chaud" if temperature >= CHAUD_C else None


def pause_voulue(temperature, entamee, rejeu):
    """Avant un essai : (quand, seuil sous lequel repartir), ou None pour partir tout de suite.
    Un rejeu attend toujours (refroidir rend la main tout de suite si le PC est déjà frais)."""
    if rejeu:
        return "rejeu", FRAIS_C
    if temperature is None:
        return None
    if not entamee:
        return ("depart", FRAIS_C) if temperature > FRAIS_C else None
    return ("entre", FRAIS_C) if temperature > ENTRE_C else None


def refroidir(f) -> bool:
    """Attend le paquet sous 70 °C, au plus 20 min (pauses gardées) ; vrai s'il y est."""
    fin = f.sy.horloge() + ATTENTE_FRAIS_S
    while True:
        t = f.temperature()
        if t is None or t < FRAIS_C:
            return True
        if f.sy.horloge() >= fin:
            return False
        f.pause(15)


def rejouable(resultat: dict) -> bool:
    detail = resultat.get("detail", "")
    return resultat["statut"] == "invalide" and not any(m in detail for m in NON_REJOUABLES)


def bilan(evenements, max_c, duree_s, rtf_bas, regime) -> dict:
    """Bilan thermique d'une fumée (06/12), calculé sur les événements du journal ; hors verdict.
    « à adapter » : arrêt 88 °C, attente plafonnée ou épreuve encore chaude après ses rejeux ;
    « à surveiller » : rejeu thermique réussi ou pauses ≥ 10 % de la durée ; sinon « efficace ».
    Sans thermomètre : « non mesuré ». `regime` : {"profil", "courbe" (ventilateurs forts posés ou
    non), "coeurs" (cœurs de la sim, « aucun » sans épinglage)}, recopié tel quel."""
    depart = next((e["c"] for e in evenements if e["type"] == "depart"), None)
    pauses = [e for e in evenements if e["type"] == "fin_pause"]
    rejeux = [{"id": e["id"], "rejeux": e["rejeux"], "issue": e["issue"]} for e in evenements if e["type"] == "fin_rejeu"]
    plafond = next((e for e in evenements if e["type"] == "plafond"), None)
    arret = next((e for e in evenements if e["type"] == "arret"), None)
    pause_s = sum(e["duree_s"] for e in pauses)
    part = pause_s / duree_s if duree_s else 0.0
    echoues = [r for r in rejeux if r["issue"] == "invalide"]
    recommandation = None
    if max_c is None:   # le départ passe par le même relevé : pas de départ sans maximum
        verdict = "non mesuré"
    elif arret or plafond or echoues:
        verdict = "à adapter"
        if plafond:
            recommandation = ("PC pas redescendu sous {:g} °C en 20 min avant « {} » : ventilateurs (courbe "
                              "forte posée ?) ou moins de cœurs pour la sim".format(plafond["sous_c"], plafond["avant"]))
        elif arret:
            recommandation = ("88 °C atteint pendant « {} » : seuil de pause plus bas (entre épreuves, {:g} °C) "
                              "ou départ plus froid ({:g} °C)".format(arret["id"], ENTRE_C, FRAIS_C))
        else:
            recommandation = "« {} » chauffe à chaque essai : épreuve qui chauffe toujours, moins de cœurs pour la sim".format(
                echoues[0]["id"])
    elif rejeux or part >= PART_PAUSES_MAX:
        verdict = "à surveiller"
    else:
        verdict = "efficace"
    return {"verdict": verdict, "recommandation": recommandation, "depart_c": depart, "max_c": max_c,
            "pauses": {q: {"nombre": sum(e["quand"] == q for e in pauses),
                           "duree_s": sum(e["duree_s"] for e in pauses if e["quand"] == q)}
                       for q in ("depart", "entre", "rejeu")},
            "pause_s": pause_s, "part_pauses": round(part, 3), "rejeux_thermiques": rejeux,
            "plafond": bool(plafond), "arret_88": bool(arret), "regime": dict(regime), "rtf_min_lu": rtf_bas}
