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
