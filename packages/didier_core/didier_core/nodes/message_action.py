"""Du StringTime décodé au message d'action : la logique PURE des nœuds audio, system (L5-5a),
relays (L5-5b) et servo (L5-5c).

Sans rclpy : le nœud mince décode le StringTime (`payload.decode`), ce module en fait le dict que
`update` de l'action attend. C'était le corps de `SubscriberNode.listener_callback` (génération 1,
D13) ; le comportement est repris tel quel :
- `{type: valeur}` toujours ;
- ANIMATION = le drapeau `anim` du message, toujours présent ;
- DURATION = le champ `time` du message, seulement s'il est non nul (un time à 0 = « pas de durée »).
"""
from theatre_contrats.topics import ANIMATION
from theatre_contrats.keys import DURATION


def construire_message_action(type_action, valeur, anim, temps):
    """Le dict passé à `action.update` pour un message décodé `valeur` (jamais None)."""
    message = {type_action: valeur}
    message[ANIMATION] = anim
    if temps != 0:
        message[DURATION] = temps
    return message
