# machines/sono

Le Pi `s` de la sono (groupe Ansible `sono`, lot L3b) : la carte son de la façade et le PCF8574
des relais (0x20, `cut_voice` sur la broche 0). Pas encore d'adresse dans `deploy/hosts` (L3c :
un Pi 4 sain de l'atelier, hors scène, sans carte relais par défaut — spec L3, question 2).
Le code : [`packages/sono_core`](../../packages/sono_core/README.md). La sim lit ce même
`sono.yaml` (5e service de `machines/sim/docker-compose.yml`).
