"""Contrat du nœud sono : noms, types, QoS (spec L3 décisions 3 et 12, geste G2).

Tout nom vient de theatre_contrats (topics.py + appareils.REGISTRE) : le nœud n'en code aucun.
Les QoS ne sont pas posées ici mais par theatre_gabarit.noeud (ordres `volatile(10)`, état
`latched()`, diagnostics fiable 10) ; elles sont écrites ci-dessous pour être GRAVÉES par
test/test_contrat_noeud.py, qui les compare à ce que fait le gabarit.
"""
from theatre_contrats import appareils

NOM_APPAREIL = "sono"
NOM_NOEUD = "sono"          # /didier/sono (machines/sono/machine.yml, noeuds_attendus)
ETAT = appareils.REGISTRE[NOM_APPAREIL]["etat"]                      # topics.SONO_ETAT
AUDIO = appareils.REGISTRE[NOM_APPAREIL]["ordres"][appareils.AUDIO]  # topics.SONO_AUDIO
RELAIS = appareils.REGISTRE[NOM_APPAREIL]["ordres"][appareils.RELAIS]  # topics.SONO_RELAIS
DIAGNOSTICS = "diagnostics"  # relatif : /didier/diagnostics, comme celui de corps_sur

# Tous les topics de l'appareil (vérifiés par verifier_appareil : relatifs, dans theatre_contrats).
TOPICS = (AUDIO, RELAIS, ETAT, DIAGNOSTICS)

STRING_TIME = "theatre_interfaces/msg/StringTime"
TYPES = {AUDIO: STRING_TIME, RELAIS: STRING_TIME, ETAT: STRING_TIME,
         DIAGNOSTICS: "diagnostic_msgs/msg/DiagnosticArray"}
# (fiable, profondeur, latché) — la forme de theatre_contrats.qos.
QOS = {AUDIO: (True, 10, False), RELAIS: (True, 10, False), ETAT: (True, 1, True),
       DIAGNOSTICS: (True, 10, False)}
# Valeur d'ordre qui arrête tout (audio) ou remet tous les relais au repos (relais).
STOP = "stop"
