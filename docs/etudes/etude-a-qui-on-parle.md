# À qui parle-t-on ? Didier devine quand se taire (T202)

Étude courte du 27/12. Décidé par David : Didier **essaie de deviner**, pas de bouton. Dans la rue,
David parlera souvent au public, à un passant ou à un régisseur devant lui.

## Aujourd'hui

Toute phrase transcrite reçoit une réponse. Au casque, deux mots suffisent en plus à couper Didier
(T188). Rien ne juge à qui la phrase s'adresse.

## Choix

**Le modèle qui écrit la réplique reçoit un outil de plus : se taire.** Il a déjà la conversation, la
situation et la phrase : aucun appel ni délai de plus.

| Piste | Verdict |
|---|---|
| Outil « on ne me parle pas » dans la réponse | **retenu** |
| Petit modèle qui juge avant | écarté : un appel et un délai de plus à chaque phrase |
| Mot d'éveil (« Didier… ») obligatoire | écarté : casse le dialogue de scène |
| Qui regarde qui, par la caméra | plus tard, comme indice de plus, si le texte ne suffit pas |
| D'où vient la voix (plusieurs micros) | écarté : matériel (étude déclenchement §4.8) |

## Règles

1. **« Stop » et les mots d'arrêt passent avant tout**, comme aujourd'hui : ils sont jugés avant le modèle.
2. **Dans le doute, il répond.** Se taire à tort devant David casse la scène ; répondre à tort fait rire.
   Il ne se tait que sur un indice positif : un autre prénom, une réponse à quelqu'un d'autre, David qui
   parle de lui à la troisième personne à un tiers, une affaire entre deux personnes (rendez-vous, prix,
   téléphone).
3. Son nom, une question ou un ordre qui le vise, ou la réponse à ce qu'il vient de demander : il répond.
4. **Se taire, c'est rien d'autre** : ni voix, ni geste, ni excuse. Le visage revient au repos et il
   continue d'écouter. La phrase reste dans l'historique, marquée « pas pour toi » : il pourra s'en
   servir s'il est appelé ensuite.
5. Coupé au casque par une phrase qui n'était pas pour lui, il se tait aussi. Sa relance habituelle
   après un silence reprend la scène.
6. Un passant qui parle DE lui (« il est drôle, ce robot ») : il a le droit de répondre, c'est du jeu.

## Mesure avant de brancher

Banc sans simulation, code de production, 40 situations écrites (20 pour lui, 20 pas pour lui, dont au
moins 10 de rue), trois passes.

| Porte | Seuil |
|---|---|
| Se tait alors qu'on lui parle | 1 sur 60 au plus |
| Se tait quand ce n'est pas pour lui | 45 sur 60 au moins |
| Gestes demandés par David encore faits | comme sans l'outil |
| Délai du premier mot | comme sans l'outil, à 100 ms près |

Une porte manquée se corrige dans le texte de l'outil, jamais par une liste de mots dans le code.

Ensuite : une séance avec David, où il parle exprès à quelqu'un d'autre.
