"""Parsing du payload roues, indépendant de ROS (stdlib uniquement).

Reproduit les formes `wheels` des séquences JSON (celles qu'acceptait l'ancien
Wheels.update de la génération 1, supprimé en L5-1) en pur : pas d'accès matériel, juste la
traduction payload JSON -> paire (gauche, droite) normalisée [-1, 1], ou
la constante STOP, ou None si non reconnu / non pertinent.

Les constantes du protocole StringTime sont dupliquées ici depuis
le contrat (theatre_contrats ; l'ancien shim utils_static est supprimé) : ce sont des clés JSON FIGÉES (47 fichiers
séquences en dépendent) et didier_drive doit rester autonome — le conteneur
de simulation n'embarque pas dadou_utils_ros. Un test unitaire
(test/test_wheels_payload.py) vérifie qu'elles ne dérivent pas du contrat (theatre_contrats).
"""

WHEELS = "wheels"
STOP = "stop"
FORWARD = "forward"
BACKWARD = "backward"
LEFT = "left"
RIGHT = "right"
SPEED = "speed"


def payload_to_pair(payload: dict) -> tuple | str | None:
    """msg JSON (déjà json.loads) -> (gauche, droite) dans [-1, 1], STOP, ou None."""
    if WHEELS not in payload:
        return None

    wheels = payload[WHEELS]

    if wheels == STOP:
        return STOP

    if isinstance(wheels, dict):
        # SPEED (réglage du plafond PWM de l'ancienne télécommande) : pas de consigne roue
        # à en tirer. Le pont ne l'applique plus depuis L4d-1a, et Wheels.update, qui le
        # traitait, est supprimé depuis L5-1 (D13) : plus personne ne le lit.
        if SPEED in wheels:
            return None
        if LEFT in wheels and RIGHT in wheels:
            # Les dicts arrivent en pourcents (-100..100), comme côté PWM.
            return wheels[LEFT] / 100, wheels[RIGHT] / 100
        return None

    if isinstance(wheels, (list, tuple)) and len(wheels) == 2:
        left, right = wheels
        left = max(-1.0, min(1.0, left))
        right = max(-1.0, min(1.0, right))
        return left, right

    if wheels == FORWARD:
        return 0.5, 0.5
    if wheels == BACKWARD:
        return -0.5, -0.5
    if wheels == LEFT:
        return -0.5, 0.5
    if wheels == RIGHT:
        return 0.5, -0.5

    # Formats vus sur le topic mais non pilotables ici :
    #   - {WHEELS: {SPEED: pct}} -> réglage vitesse (legacy, plus lu par personne depuis L5-1).
    #   - "UP" / "down" (D-pad manette, boutons UP/DOWN de la télécommande) : le
    #     robot legacy ne les traite pas non plus, on ne les invente pas ici.
    return None

