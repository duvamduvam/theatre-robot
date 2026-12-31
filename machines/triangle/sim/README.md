# Le robot triangle dans la sim

Le nouveau robot (concept « triangle-3roues » du dépôt des plans) entre dans le **même monde Gazebo**
que Didier. Il a son conteneur, ses deux paquets et ses noms `/triangle/…` ; rien ne le relie au code
de Didier, et rien n'a changé chez Didier. On l'ajoute et on le retire pendant que la sim tourne.

![Le robot triangle à côté de Didier, monde stage](a-cote-de-didier.png)

```bash
cd machines/triangle/sim
TRIANGLE_PRES_DE=dadou_robot docker compose up -d --build   # posé à 2 m à gauche de Didier
./piloter.sh                                                # clavier : la touche se tient
docker compose down                                         # il s'en va, la sim continue
```

`TRIANGLE_POSE="x y lacet"` le pose à un endroit précis du monde. Monde relancé : relancer aussi ce conteneur.

| Morceau | Rôle |
|---|---|
| [`packages/triangle_drive`](../../../packages/triangle_drive) | la conduite (`cmd_vel` → trois roues orientables) ; resservira sur le vrai robot |
| [`packages/triangle_sim`](../../../packages/triangle_sim) | le modèle Gazebo, son pont, son lancement |
| `machines/triangle/sim` | le conteneur, le clavier, l'épreuve |

**Ce que la conduite applique** (décisions du concept) : roues orientées par le plus court chemin, marche
arrière comprise ; fils limités à ±2 tours, détordus après 2 s d'arrêt ; aucune traction tant qu'une roue est à
plus de 45° ; 0,4 s sans `cmd_vel` et il freine. Plafond de 1 m/s, choisi pour débuter.

**Le corps** se commande en radians (`std_msgs/Float64`) : `/triangle/<nom>/position`, avec `tangage`, `roulis`
(±12° chacun), `visage`, `bras` (sans fin), `epaule_gauche`, `coude_gauche`, `epaule_droite`, `coude_droite`.

**À ne pas croire sur parole** : les masses (50 kg en tout) et les couples sont estimés, rien n'est pesé. Cette
sim montre les mouvements ; elle ne prouve pas que le vrai robot ne basculera pas. Ni capteurs, ni voix, ni LED
animées, ni corps sûr : **il ne voit pas les obstacles**.

**Épreuve** (3 m libres devant et à gauche, une demi-minute de temps simulé) :
`docker exec triangle-sim bash -c '. install/setup.sh && python3 epreuve.py'`
Réussie le 29/12 (7 sur 7, monde `stage`, à côté de Didier) ; `docker compose down` retire bien le robot seul.
