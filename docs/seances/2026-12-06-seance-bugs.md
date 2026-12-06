# Séance sim du 06/12 au soir : tri des bugs joués (I0) et jeu libre

Monde `chantiers`, `seance-chantiers.sh` sur `main` 8eed7af9, 21:20-21:40, David au micro.

## Tri visuel des 6 bugs joués (porte d'I0)

| Bug | Verdict |
|---|---|
| bégaiement | gardé |
| écran noir | gardé |
| glitch visage | gardé |
| lumières folles | gardé |
| mise à jour | gardé |
| faux redémarrage | **à retoucher** : 3,6 s de noir au début, pris pour une panne (relancé avant la fin du noir à chaque essai) ; viser 1,5 s de noir, puis le démarrage, retour à 9 s. À faire en I1. |

Remarque de David : les bugs ne touchent que le visage. C'est le périmètre voulu de la classe V
(visage, son, lumières ; jamais les roues, décision du 17/11) ; les bugs cou et bras (classe M)
attendent le protocole caméra (I5).

## Jeu libre : la parole promet, le corps ne suit pas

Temps de réponse et conversation bons. Sept répliques racontent un acte du corps qui n'a pas eu
lieu ; une seule racine : les échecs et refus du corps sont muets, la bouche comble avec la carte.

| Heure | Didier dit | Ce qui s'est passé | Ticket |
|---|---|---|---|
| 21:26 | « je regarde tout de suite » (le tabouret) | pause + regard vers `table_basse` (pas de tabouret dans le monde) : tête seule, il ne se retourne pas | T95 |
| 21:26 | « je m'approche encore un peu » | aucun geste | T92 |
| 21:27 | « me voilà au bon angle » | pivot 180° accepté par le jeu, puis `stalled` en 2 s (0 m) : zone ARRET à 0,6 m de la table | T90, T91 |
| 21:34 | « la flaque bleu sombre, à neuf mètres » | flaque invisible à la caméra, connue par la carte | T93, T96 |
| 21:34 | « je n'y vais pas » | aucun geste : la route passe sur la flaque, il roule dedans | T92 |
| 21:36 | « à droite il y a la grue » | regard −60° refusé 5 fois (`look ignoré : une séquence a la main`) | T91, T94 |
| 21:36 | « le truc rouge, je le cherche toujours » | aucun geste | T92 |

Impasse : garé à 0,6 m de la table basse, ni recul ni pivot possibles (T90) ; replacé au départ
de la rue à la main (téléportation sim).

## Suite

T90 (décision de sécurité, étude Fable puis David) ; T91 à T96 = cahier d'épreuves de S4 ;
retouche du faux redémarrage en I1 (l'impro reste gelée jusqu'à deux séances sim propres).
