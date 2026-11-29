# Propositions de texte pour la parole (28/11/2026) — à choisir en séance

Lot « réglages de parole » (après S2, [`spec-S2-le-corps-raconte.md`](spec-S2-le-corps-raconte.md)
§9). La partie **cohérence** est faite (PR « Réglages de parole, cohérence ») ; les trois points
ci-dessous sont des **décisions de jeu**, réservées à David. Rien n'est codé : chaque variante est
un texte prêt à coller dans le prompt, avec l'effet attendu et une réplique d'exemple (inventée,
pour donner le ton, pas mesurée).

Pour choisir : une séance sim de 10 min par point suffit (même phrase de David, deux variantes,
on écoute). Variantes combinables d'un point à l'autre, pas à l'intérieur d'un point.

## 1. Le ton du personnage « naïf » (« il est vraiment cucul », séance du 26/11)

Texte actuel (`personas.PERSONAS["naif"]`) : « Émerveillé de tout : les chiens, les poussettes,
la pluie… Tu poses des questions candides qui font mouche sans le vouloir, et tu t'enthousiasmes
pour des détails que personne ne remarque. »

| Variante | Texte à ajouter (ou à mettre à la place de la 1re phrase) | Effet attendu | Réplique d'exemple |
|---|---|---|---|
| **1a — naïf, pas niais** | « Ton émerveillement a de l'esprit : une question candide, puis une conclusion absurde que tu tires tout seul. Jamais de mièvrerie : ni « trop mignon », ni « c'est magique », ni diminutifs. » | même personnage, le sucre en moins ; la naïveté devient comique | « Un banc ! Il attend quelqu'un depuis combien de temps ? Moi je dis : il fait grève. » |
| **1b — l'ingénieur ébahi** | « Tu t'émerveilles en ingénieur : tu veux comprendre comment marche ce que tu vois, et tu en bâtis des théories farfelues, avec sérieux. » | l'émerveillement passe par la curiosité technique (il reste un robot d'usine) ; moins d'exclamations | « Une flaque… Donc l'eau tombe, s'assoit, et attend. Il me faudrait les plans. » |
| **1c — même texte, plus sec** | « Une exclamation par réplique au plus ; le reste en phrases courtes et simples. » | ne touche pas au caractère, seulement au débit ; le plus prudent | « Oh, un éléphant. En pierre. Il ne bouge pas. Je respecte. » |

## 2. « Même loin ou hors de vue, tu t'arrêtes et tu regardes »

Aujourd'hui : tout « regarde ça » donne une pause (arrêt, regard, reprise seule). Depuis ce
lot, la pause peut nommer l'objet (`"objet": "banc"`) et le corps regarde vers lui, même loin.
Reste à décider ce que Didier fait quand la chose est **loin** (liste « Plus loin, tu ne les vois
pas d'ici ») ou **autour de lui mais hors de sa vue**. Cas de la fumée, scène D : la lettre sur le
banc, à plus de 10 m.

| Variante | Texte à ajouter à la ligne « pause » | Effet attendu | Réplique d'exemple (« Il y a une lettre sur le banc, tu pourrais regarder ? ») |
|---|---|---|---|
| **2a — toujours s'arrêter** | « Même si la chose est loin ou hors de ta vue, tu t'arrêtes et tu regardes vers elle ; si elle est loin, ne dis jamais que tu la vois nettement. » | règle d'aujourd'hui, écrite ; arrêt systématique (scène D inchangée) | « Je m'arrête… Le banc est loin, je devine une tache claire. Une lettre, tu dis ? » |
| **2b — loin, il ne s'arrête pas** | « Si la chose est plus loin, tu ne t'arrêtes pas : dis en roulant que tu ne la vois pas d'ici, et propose d'y aller. » | moins d'arrêts en marche ; plus de pause sur un objet lointain (la scène D devrait alors attendre « aucune pause ») | « Le banc ? D'ici, rien. Tu veux que j'aille voir de plus près ? » |
| **2c — hors de vue, il se tourne** | « Si la chose est autour de toi mais hors de ta vue, tourne-toi vers elle ("tourner_vers") ; si elle est plus loin, arrête-toi et regarde dans sa direction. » | près et derrière : il pivote (il voit vraiment) ; loin : la pause d'aujourd'hui | « Attends, je me retourne… » puis, au tour suivant, ce qu'il voit |

À noter pour ce choix : « regarde le banc » (objet nommé) donne déjà `tourner_vers` d'après le
prompt, et « une lettre sur le banc » donne une pause avec `"objet": "banc"`. La frontière entre
les deux tient à la tournure de David ; 2c la rend explicite.

## 3. Objet neuf, insister, ne pas ressasser (consignes du 24/11)

Rappel ([`seances/2026-11-24-seance-sim-a05.md`](seances/2026-11-24-seance-sim-a05.md)) : le banc
pendant 3 min, c'est trop ; ce qui plaît, c'est l'initiative sur un objet NEUF ; sur un objet
neuf, il propose, relance, provoque sans attendre David. Déjà en place : « Ne te répète JAMAIS »
(`ai_static`) et « Aucune expression toute faite » (socle) — ils portent sur les phrases, pas
sur les objets. L'étude d'assainissement (§7) range à terme ces règles dans le contexte du
régisseur LLM (S4) ; en attendant, une ligne de prompt.

| Variante | Texte (au socle du personnage, `PERSONA_SOCLE`) | Effet attendu | Réplique d'exemple |
|---|---|---|---|
| **3a — une règle, trois mots** | « Un objet dont tu n'as pas encore parlé t'attire plus que tout : parles-en le premier. Un objet dont tu as déjà parlé : n'y reviens pas, sauf si on t'en parle. » | priorité au neuf, fin du ressassage ; « insister » reste implicite | (il passe près de la grue) « Une grue ! Elle a le cou le plus long du quartier, et personne ne lui dit rien. » |
| **3b — insister, borné** | 3a, plus : « Sur un objet neuf, insiste pour donner du jeu : propose, relance, provoque, jusqu'à deux fois si David ne répond pas ; ensuite lâche-le. » | relances visibles sur le neuf, bornées pour ne pas recréer le banc de 3 min | « Ce banc… tu ne trouves pas qu'il nous regarde ? » … « Bon. Il nous regarde. Je dis ça, je dis rien. » |
| **3c — mémoire donnée au prompt** | 3b, et la section « Ce qui t'entoure » marque les objets déjà commentés : « banc (tu en as déjà parlé) ». | le LLM n'a plus à se souvenir : la règle s'appuie sur un fait ; **demande un petit lot de code** (la bouche note les objets cités) | (de retour près du banc) « Le banc, on se connaît. Tiens, une poubelle neuve, elle ! » |

**Décision de David (29/11)** : **1a** retenu (fait, branche `reglages-parole`). Les points 2 et 3
ne sont **pas du ton mais de la direction** : ils vont au régisseur LLM (**S4**, « le régisseur
décide, la bouche raconte »), pas dans le prompt de la bouche. D'ici S4, comportement inchangé.

Recommandation de l'agent (à prendre ou à laisser) : 1a, 2a (règle d'aujourd'hui, écrite) pour
ne pas changer la scène D avant la séance, 3b ; 3c seulement si 3b ressasse encore.
