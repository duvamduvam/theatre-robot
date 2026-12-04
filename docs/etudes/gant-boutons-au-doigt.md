# Boutons au doigt : relevé du 04/12 (après l'arrêt d'E4)

Pourquoi : E4 arrêté sur panne du gant (T52 faux contact qui redémarre la télécommande, T53 trois
touches muettes et deux intermittentes). David : « mon système ne tient pas très bien ». Rien d'acté.

Relevé web du 04/12 (agent chercheur-web, peu de pages lues : la plupart des prix viennent de résumés
de recherche, **aucun prix confirmé sur la page marchande** — à relire avant tout achat).

| Piste | Ce qu'on sait | Limite |
|---|---|---|
| Bague de présentation du commerce (ex. Voviggol) | dongle USB 2,4 GHz (pas BLE), vue comme clavier sous Linux (`evtest`), testée sur scène en radio chargée ([test 02/2025](https://shkspr.mobi/blog/2025/02/review-voviggol-finger-ring-presentation-clicker/)) ; ~20 £ déduit, non lu | boutons petits, interrupteur fragile, pas de battement : un STOP perdu ne se voit pas |
| Tap Strap 2, Genki Wave | gestes ou mouvement, pas des boutons ; Genki sans Linux officiel | cher, hors besoin |
| Boîtier BLE maison (Seeed XIAO nRF52840, CircuitPython) | ~12-15 € (résumés RS, Gotronic) ; BLE HID, reconnexion auto | latence non mesurée sous Linux ; STOP radio sûr = battement + perte de lien = arrêt (brevets seulement, aucune norme lue) |
| Filaire refait | connecteur magnétique 4 plots au poignet (EDAC 685G0524P50110E, ~17 € TTC DigiKey, non lu) ; littérature e-textile : la panne vient de la jonction rigide/tissu, anti-traction obligatoire | travail d'atelier |
| Magie | MATT+ (BLE caché dans un faux pouce), Appmazing Thumb Controller | prix non trouvés, appli iOS |

Constat de l'atelier : le gant actuel est un clavier **matriciel** 3 × 4 : un fil de ligne ou de colonne
fatigué touche plusieurs boutons à la fois ; 5 boutons câblés chacun sur sa broche (plus une masse)
isolent les pannes, et le logiciel (`G;seq;masque;crc8`, `gant.touches`) n'en change pas.

## Besoin dit par David (05/12)

- **4 boutons sur une seule main**, un par doigt (index à auriculaire), pressés par le pouce : le pouce ne
  s'appuie pas sur lui-même. Les 4 actions qui agissent tiennent : STOP, SUIVANT, C'EST MOI, REGARD
  LIBRE (STOP IMPRO est réservée, décision 16).
- **Vraiment discret et pratique.** Vécu : il avait fait deux gants mais n'en prenait qu'un, la main droite
  plus libre sans gant. Donc une main, et le moins de gant possible (bagues ?).
- **Plus d'actions par combinaisons** si besoin (David, 05/12) : deux boutons ensemble (ex. index +
  auriculaire) = une autre action. À tenir : STOP reste un bouton SEUL et agit même dans une
  combinaison (décision 77 : un STOP efface les autres touches du même tic) ; une combinaison se lit
  sur le masque complet, donc l'hôte doit attendre un court instant avant d'agir sur un bouton seul
  qui pourrait commencer une combinaison (à trancher : délai ou relâchement).

## Relevé dans Chrome (05/12, prix lus sur la page)

- **Bagues multi-boutons du commerce** : « bague 7 boutons » à 12,99 € (Amazon.fr, liste de résultats ;
  liaison et Linux non lus), même chose chez ManoMano (prix non trouvé). Les autres bagues n'ont qu'un
  bouton. Les faux pouces de magicien sont écartés par David : 350 € à 950 € pour MATT+, 127 $ et 175 $ pour les autres.
- **Contacts conducteurs, sans bouton** ([herebefrogs/dataglove-as-numpad](https://github.com/herebefrogs/dataglove-as-numpad)) :
  une pastille de tissu conducteur par doigt, le pouce relié à la masse ; toucher un doigt du pouce
  ferme le circuit. C'est la piste la plus discrète et la plus simple (aucune pièce mobile). Le risque
  à vérifier est la peau en sueur qui fait un pont : il faut une résistance de rappel forte (quelques kΩ),
  pas le rappel interne d'environ 50 kΩ, et des pastilles isolées de la peau côté doigt.
- **Composants** (Gotronic, 05/12) : Seeed XIAO RP2040 6,50 € TTC, XIAO nRF52840 Sense 19,90 € TTC,
  QT Py RP2040 11,90 € TTC (un second prix est affiché, non identifié). Micro-interrupteurs 3 × 4 × 2 mm :
  prix ambigu sur Amazon.

## Fiches lues dans Chrome (05/12, détail : `~/tmp/didier/releves/releve-bagues-telecommande-2026-12-05.json`, hors dépôt)

| Fiche Amazon.fr | Prix | Ce qu'elle dit | Avis |
|---|---|---|---|
| B0H9QD2KD3, bague 7 boutons | 12,99 € | iOS par l'accessibilité ; Linux, veille, autonomie non dits ; 4 × 2,5 × 3 cm | 3,2/5 (13) : touches petites au toucher, il faut **parfois appuyer pour la réveiller** |
| B0CJXZD4NW, bague 7 boutons | 26,13 € | BT 5.3, iOS/Android, 120 h avec étui, 10 m | non lus |
| B0CW9QLM6S, bague 9 boutons | 16,46 € | BT, iOS/Android, 10 m | aucun |
| B0CDG5HCCH, 8BitDo Micro | 26,16 € | manette de poche 16 boutons, croix, BT, Raspberry Pi cité, mode clavier | non lus |
| B08JGFNLPC, mini manette à joystick | 15,70 € | BT 3.0, 19 g, 40 h | joystick à 4 directions seulement |

Aucune fiche ne donne le délai de mise en veille ni ce que fait le premier appui. Gants à contacts :
tutoriels repérés (everydayetextiles, Instructables), aucun exemple porté documenté et lu.

## Mini manettes à stick analogique (Chrome, 05/12 ; détail `~/tmp/didier/travaux/releve-manettes-une-main-2026-12-05.json`)

Pour conduire (chemin roues : rien ne s'y branche sans décision de David écrite et relecture adverse).

| Fiche Amazon.fr | Prix | Ce qu'elle dit | Avis |
|---|---|---|---|
| B0G4ZKT6SQ ShanWan Q36PRO | 18,99 € | stick à effet Hall, une main, ~8,8 × 5,3 × 2,4 cm (colis) | 4,0 (36) ; un avis : un seul stick analogique |
| B0H9RCZZDZ Joy-Con (L) | 35,99 € | 49 g, Bluetooth, Switch | 4,4 (69) ; un stick mort après 15 j |
| B0H44DK6RG IINE Retro Pocket | 29,03 € | sticks Hall, 83 g, BT ou filaire | 4,6 (91) |
| B0B3DH1Z4P 8BitDo Lite 2 | 39,14 € | sticks, 73 g, BT ou USB-C, Raspberry Pi cité | 4,5 (1 539) ; déconnexion sous PC après ~30 s |
| B0BWBCRVYN Changor PL-608 | 24,99 € | « joystick » non confirmé analogique, BT 3.0 | 2,8 (3) |

Écartées : la VOANZO, une bague de casque VR (pas de diagonale d'après les avis), l'IINE Mini (croix seulement), et une poignée de téléphone (280 g).
Linux : seule la Lite 2 cite le Raspberry ; extraits Reddit (non lus, Reddit bloqué) sur l'instabilité
Bluetooth des Joy-Con sous Linux et la calibration evdev effacée par udev.

## Décidé le 05/12

- Les bagues à joystick sont jugées trop grosses par David. Le joystick sera **fait maison**, à partir des
  sticks de manette PS et de PSP qu'il a déjà (sticks analogiques, lus par l'ADC d'un RP2040 comme le
  manche actuel). Étude du boîtier de conduite : T49/T50 ; rien sur les roues sans décision écrite et
  relecture adverse.
- **David commande les boutons** (bague télécommande du commerce). À son arrivée : relevé des touches
  sur la télécommande (`evtest`), mise en veille et premier appui perdu, délai, portée, autonomie sur une séance.
