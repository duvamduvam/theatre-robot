<div align="center">

<img src="docs/pictures/bout-small.jpeg" alt="Didier sur scène, éclairé en rouge : deux gros yeux lumineux, une bouche de LED, un torse de tôle et de bois sur deux roues" width="420">

# Didier, robot de théâtre

**Il parle, il se vexe, il tombe en panne exprès, et il est amoureux de tout le monde.**

[![tests](https://github.com/duvamduvam/theatre-robot/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/duvamduvam/theatre-robot/actions/workflows/tests.yml)
![ROS 2 Jazzy](https://img.shields.io/badge/ROS_2-Jazzy-22314E)
![Gazebo Harmonic](https://img.shields.io/badge/Gazebo-Harmonic-F58113)
![Raspberry Pi](https://img.shields.io/badge/Raspberry_Pi-4_et_5-C51A4A)

[Ce qu'il sait faire](#ce-quil-sait-faire) · [Comment ça marche](#comment-ça-marche) · [L'essayer en simulation](#lessayer-en-simulation) · [Se repérer dans le code](#se-repérer-dans-le-code)

</div>

> 🇬🇧 *Didier is a home-built street-theatre robot: ROS 2, two Raspberry Pis, an LED face, a voice and a talent for fake breakdowns. This repository holds everything: robot, vision, remote, simulation and deployment. Documentation is in French.*

Didier est un personnage avant d'être une machine. Il partage la scène, et bientôt la rue, avec un
comédien : il lui répond, regarde les gens, s'intéresse à une poubelle, s'ennuie, exagère.
Ce dépôt contient tout ce qui le fait vivre.

## Ce qu'il sait faire

| | |
|---|---|
| 🗣️ **Tenir une conversation** | Il écoute, répond avec sa voix, et on peut lui couper la parole. |
| 😳 **Montrer ce qu'il ressent** | Yeux et bouche en LED, rubans lumineux, bras et cou suivent son humeur. |
| 🎭 **Improviser** | Il choisit seul quoi faire : aller voir un objet, faire une remarque, bouder. |
| 💥 **Tomber en panne, pour rire** | Sept faux bugs joués : court-circuit, bégaiement, faux redémarrage… |
| 👀 **Regarder** | Une caméra lui dit où sont les gens et ce qui l'entoure. En simulation, il commente aussi ce qu'il voit : un pantalon bordeaux, un photographe. |
| 🚶 **Aller vers les gens** | En simulation : « Suis-moi » et il suit le comédien, « Va voir les gens » et il s'approche d'un passant. |
| 🛑 **S'arrêter** | « Stop ! », télécommande ou arrêt d'urgence : la sécurité passe avant le jeu. |

<div align="center">
<img src="docs/etudes/visage/vie-du-visage.gif" alt="Le visage LED de Didier : les yeux bougent et clignent" width="200">
<br><em>Son visage : quelques dizaines de LED, et déjà un regard.</em>
</div>

### Où il en est

| | En simulation | Sur le vrai robot |
|---|---|---|
| Voix, conversation | ✅ | 🔧 testées sur le Raspberry Pi, à régler sur scène |
| Visage, lumières, bras, cou | ✅ | ✅ joués en spectacle, nouvelles animations à revoir |
| Improvisation et bugs joués | ✅ | ⏳ après la simulation |
| Rouler tout seul | ✅ | ⛔ pas encore : l'électricité est refaite d'abord |

Le détail, chantier par chantier : [`docs/chantiers.md`](docs/chantiers.md).

## Comment ça marche

```mermaid
flowchart LR
    public(["🎤 Le comédien et le public"]) --> tete
    subgraph tete["Tête (Raspberry Pi 5)"]
        direction TB
        ecoute["écoute et caméra"] --> parole["réplique"]
    end
    parole -- "ce qu'il aimerait faire" --> jeu["Sélecteur de jeu<br>décide de tout geste"]
    regie["🎮 Télécommande et page de scène"] --> jeu
    jeu --> surete["Corps sûr<br>ralentit ou arrête"]
    jeu --> corps["Visage, bras, lumières, sons"]
    surete --> roues["Roues"]
    stop["🛑 Arrêt d'urgence"] --> roues
```

Trois règles tiennent l'ensemble :

1. **La bouche raconte, elle ne commande pas.** Un seul programme décide de ce que fait le corps.
2. **Personne ne contourne la sécurité des roues.** Sans ordre récent, elles s'arrêtent.
3. **Tout passe d'abord en simulation**, avec les mêmes programmes que sur le robot.

Pour aller plus loin : [`docs/architecture.md`](docs/architecture.md).

## L'essayer en simulation

<img src="docs/pictures/page-scene/apres-1600.png" alt="La page de scène : Didier roule dans une rue simulée, avec sa caméra, son visage et les boutons GO et STOP">

Il faut Linux et Docker, ainsi qu'une carte graphique visible dans `/dev/dri`. La première
construction est longue.

```bash
git clone https://github.com/duvamduvam/theatre-robot.git
cd theatre-robot/machines/sim
docker compose build
WORLD=chantiers REHEARSAL=true FACE=true HEADLESS=true docker compose up -d
```

Ouvre ensuite **<http://localhost:8765/scene>**, clique sur **Route ON** puis **GO** : Didier part en
balade. Pour tout éteindre : `docker compose down`.

La conversation demande en plus une clé d'accès à un modèle de langage, et les sons du spectacle ne
sont pas publiés. Séance complète, réglages et épreuves : [`docs/operations.md`](docs/operations.md).

## Se repérer dans le code

| Dossier | Ce qu'on y trouve |
|---|---|
| [`packages/`](packages/) | **Quoi** : un paquet ROS 2 par fonction. `didier_*` pour le robot, `telecommande_*` et `sono_*` pour les appareils, `theatre_*` pour le commun |
| [`machines/`](machines/README.md) | **Où** : ce qui tourne sur chaque machine, simulation comprise |
| [`data/`](data/) | Ce que Didier joue : séquences, expressions, lumières, dessins du visage |
| [`deploy/`](deploy/README.md) | L'installation des Raspberry Pi, en une commande par machine |
| [`docs/`](docs/README.md) | Architecture, opérations, études, comptes rendus de séances, matériel |
| [`atelier/`](atelier/) | Essais et programmes des microcontrôleurs, jamais déployés |
| [`legacy/`](legacy/) | Archive des quatre anciens dépôts, réunis ici fin 2026 |

**Par où entrer ?** Le jeu : [`didier_jeu`](packages/didier_jeu/README.md). La parole :
[`didier_vision`](packages/didier_vision/). Les roues : [`didier_drive`](packages/didier_drive/).
Ce qui reste à faire : [`docs/tickets.md`](docs/tickets.md).

## Sécurité

Didier pèse son poids et roule au milieu des gens. Ne branche pas ce code sur de vraies roues sans
arrêt d'urgence câblé et sans avoir lu les règles de [`CLAUDE.md`](CLAUDE.md) et
[`docs/operations.md`](docs/operations.md).
