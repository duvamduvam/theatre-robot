"use strict";
/*
 * Page « scène » de Didier -- caméra | visage LED | conversation, plus les
 * commandes de la répétition. Vanilla JS, pas de framework, pas de build.
 * La liaison (WebSocket, auth, heartbeat, envoi des cmd, bandeau, flux MJPEG,
 * bouton catalogue délégué) vient de commun.js : ici, seulement ce qui est
 * propre à la scène.
 *
 * COULISSES VISIBLES depuis le 18/11 (re-décision de David ; l'étude répétition
 * simulée §13.1 disait « David ne voit pas le tirage ») : le panneau « Coulisses »
 * montre le metteur en scène (chat_situation, chat_prompt en flux ; mission_state
 * dans `state`) et, en sim, le journal du régisseur (rehearsal/journal, flux),
 * pannes et lubies comprises. Repliable, état mémorisé : le replier = s'entraîner
 * à l'aveugle. Conséquences de code, à ne pas « améliorer » :
 *  - de `state` (toutes les 2 s) on ne lit que chat_state, persona_state,
 *    route_state, follow_state, follow_info, chat_audio_chain (branchement du son, 31/10), rehearsal/state
 *    (séance + arrêt vocal, 31/10 : le régisseur n'y met AUCUNE panne),
 *    camera_state, camera_source_state, camera_sources et mission_state ; JAMAIS
 *    chat_instruction ni route_speed (masqués par le pont, TOPICS_MASQUES : les
 *    coulisses passent par les topics dédiés, pas en levant ce masque) ;
 *  - le curseur de vitesse est une CONSIGNE sans relecture : il ne se recale
 *    pas sur ce que le robot a reçu ;
 *  - le texte soufflé n'est pas affiché à l'envoi : il apparaît dans le fil
 *    quand Didier l'a ENTENDU (chat_transcript, après d'éventuelles pannes de
 *    compréhension) -- c'est précisément ce que David doit voir.
 *
 * Éditeur des données (lot L1d-3, scene_editeur.js) : présent seulement
 * si hello.data_edit ; écrit par les types WebSocket data_edit / valider_roues
 * (avis_bug : l'avis sur un bug joué, scene_led.js),
 * lit GET /api/data et les flux data_edit_result, validation_sim, roues_refusees.
 *
 * Découpage (L5-7c, D11) : scripts CLASSIQUES, une seule portée globale, chargés par
 * scene.html dans cet ordre, après commun.js et lumieres.js (un nom déclaré deux fois
 * tue la page) :
 *   scene.js               constantes, personas, crochet de liaison, état (`state`)
 *   scene_audio.js         onglet « Audio »
 *   scene_led.js           bandes LED (peinture) et bugs joués
 *   scene_conversation.js  fil de conversation, saisies, ticket, crochet ack/err
 *   scene_corps.js         corps sûr (« Réarmer ») et vitesse de la route
 *   scene_vues.js          flux visage / perception / extérieur, vue principale
 *   scene_coulisses.js     coulisses (lecture seule)
 *   scene_jeu.js           panneau « Jeu », gros STOP, « Suis-moi », battement
 *   scene_editeur.js       éditeur des données
 *   scene_appareils.js     tuile « Appareils »
 *   scene_partenaire.js    le clavier : partenaire de scène aux flèches (T101, sim), Entrée, Échap
 *   scene_onglets.js       onglets du panneau de droite, pastilles d'alerte
 *   scene_demarrage.js     EN DERNIER : installation des panneaux, puis connexion
 */

// Reste sur le pont qui sert la page : une cible mémorisée par la console (ex. le
// vrai Didier) ne doit pas rediriger en silence une page ouverte sur la sim.
liaison.suivreCible = false;

// Personnalités proposées : liste GRAVÉE ici, pas lue du catalogue. Les personas
// vivent côté Pi vision (didier_vision.ai.personas) que le pont web ne connaît pas ; en
// ajouter une = l'ajouter là-bas ET ici (persona inconnue du node = ignorée).
const PERSONAS = [
  ["bougon", "Bougon"],
  ["naif", "Naïf"],
  ["vantard", "Vantard"],
  ["mauvaisefoi", "Mauvaise foi"],
];

// chat_state (latché par chat_node) -> libellé du badge.
const LIBELLE_ETAT_CHAT = {
  off: "off",
  listening: "écoute",
  thinking: "réfléchit",
  speaking: "parle",
};

// route_state (latché par le cheminement) -> libellé du badge.
const LIBELLE_ETAT_ROUTE = {
  on: "route en marche",
  off: "route arrêtée",
};

// rehearsal/state.seance (latché par le régisseur) -> libellé du badge.
const LIBELLE_ETAT_SEANCE = {
  attente: "séance : en attente",
  en_cours: "séance : en cours",
  terminee: "séance : terminée",
};

// camera_state (latché côté vision) -> libellé du badge, SELON LA SOURCE
// (camera_source_state) : l'état dit si l'entrée de la perception produit des
// images. En source Gazebo, la webcam est FERMÉE — afficher « webcam allumée »
// était faux (18/11) ; « on » Gazebo = des images arrivent vraiment.
const LIBELLE_ETAT_CAMERA = {
  webcam: { on: "webcam allumée", off: "webcam coupée" },
  gazebo: { on: "caméra Gazebo : images reçues", off: "caméra Gazebo : aucune image" },
};

// camera_source_state (latché côté vision) -> mot affiché dans le titre du panneau.
const LIBELLE_SOURCE = {
  webcam: "(webcam)",
  gazebo: "(Gazebo)",
};

// Qui parle dans chat_transcript : david = le texte que Didier a ENTENDU,
// didier = chacune de ses phrases.
const ROLES = { david: "David", didier: "Didier" };

// Messages gardés dans le fil (les plus anciens sont retirés).
const FIL_MAX = 300;
// Le fil suit les nouveaux messages tant que le lecteur est à moins de cette
// distance (px) du bas ; au-delà il relit l'historique, on ne le déplace pas.
const FIL_BAS_PX = 40;

// Curseur de vitesse : pas de 0,05 (le fader de la télécommande est aussi fin).
const VITESSE_PAR_UNITE = 20;

// Flux du visage : face_sim sert son MJPEG sur SON port, pas via le pont.
const PORT_VISAGE = 8766;
const CLE_URL_VISAGE = "sceneUrlVisage";

// --- Personnalités ---------------------------------------------------------------

function construirePersonas() {
  const groupe = $("groupe-persona");
  PERSONAS.forEach(([nom, libelle]) => {
    groupe.appendChild(creerBoutonCatalogue("persona", nom, libelle));
  });
}

// --- Liaison : ce qui dépend de l'écriture et du mode ----------------------------

liaison.surLiaison = () => {
  // Boutons d'action inertes en lecture seule (le serveur refuse déjà), sauf le STOP. Le champ
  // visage et le ⟳ restent actifs : regarder ne demande pas l'écriture.
  // Éditeur : « Charger » reste actif (lire ne demande pas l'écriture), pas les envois.
  document.querySelectorAll(".bouton-catalogue, #scene-form-texte button, "
      + "#scene-form-consigne button, #scene-vitesse, .jeu-bouton:not(.jeu-stop), #jeu-cible-va-la, #suis-moi, "
      + "#editeur-envoyer, #editeur-rejouer, #editeur-valider-roues, .roues-valider, #editeur-image-envoyer, #bugs-couper, #danses-couper, #impro, "
      + "#audio-tester, #audio-redetecter, .appareil-bouton")
    .forEach((el) => { el.disabled = !state.isWriter; });
  majEditeurVisible();
  majAvisBugs();
  majAudioVisible();
  majBoutonRearmer();
  // Route / vitesse / séance : seulement si le serveur les accepte (hello.rehearsal).
  document.querySelectorAll(".scene-repetition").forEach((el) => {
    el.hidden = !state.rehearsal;
  });
  // Panneau « Ce que Didier voit » : seulement si le serveur sert /perception.
  // Le flux n'est chargé qu'à la première annonce (puis relancé par ⟳).
  // Idem pour « Didier vu de l'extérieur » (/exterior, caméra de poursuite sim).
  $("scene-exterieur").hidden = !state.exterior;
  if (state.exterior && !fluxExterieur.charge) {
    fluxExterieur.charge = true;
    fluxExterieur.charger();
  }
  perceptionAnnoncee = Boolean(state.perception);
  majVisibilitePerception();
  if (state.perception && !fluxPerception.charge) {
    fluxPerception.charge = true;
    fluxPerception.charger();
  }
};

// --- État (message "state", toutes les 2 s) ---------------------------------------

function valeurTopic(topics, nom) {
  const info = topics[nom];
  if (!info) {
    return null;
  }
  // Le pont DÉCODE les payloads JSON (chat_audio_chain arrive en objet) :
  // on le resérialise plutôt que d'obtenir « [object Object] » (vécu le 31/10).
  return typeof info.msg === "object" && info.msg !== null ? JSON.stringify(info.msg) : String(info.msg);
}

// Surbrillance verte du bouton dont la valeur est l'état RÉEL (pas le dernier
// clic) ; attendu = null -> aucun bouton vert (pas de node derrière).
function surlignerGroupe(groupeId, attendu) {
  document.querySelectorAll("#" + groupeId + " .bouton-catalogue").forEach((btn) => {
    btn.classList.toggle("en-cours", attendu !== null && btn.dataset.value === attendu);
  });
}

function majBadgeEtat(id, libelles, valeur, actif) {
  const badge = $(id);
  // Vide quand on ne sait rien : le CSS masque le badge (pas de « — » orphelin).
  badge.textContent = valeur === null ? "" : (libelles[valeur] || valeur);
  badge.className = "badge " + (actif ? "badge-on" : "badge-off");
}

// T284 : phrases captées et jetées de suite (chat_hearing). Dès trois, le badge le dit : « écoute » laissait
// David parler dans le vide. Même seuil que l'alerte de la tête et de l'onglet Audio.
const JETES_ALERTE = 3;
let jetesDeSuite = 0;

function majBadgeChat(chat) {
  const sourd = chat !== null && chat !== "off" && jetesDeSuite >= JETES_ALERTE;
  majBadgeEtat("scene-etat-chat", LIBELLE_ETAT_CHAT, chat, chat !== null && chat !== "off");
  if (sourd) {
    $("scene-etat-chat").textContent = "ne te comprend pas (" + jetesDeSuite + " phrases) : voir Audio";
    $("scene-etat-chat").className = "badge badge-alerte";
  }
}

function compterJetes(h) {
  if (h.verdict === "gardé") {
    jetesDeSuite = 0;
  } else if (typeof h.jetes_de_suite === "number") {
    jetesDeSuite = h.jetes_de_suite;
  }
}

function afficherEtatScene(msg) {
  const chat = valeurTopic(msg.topics, "chat_state");
  const persona = valeurTopic(msg.topics, "persona_state");
  const route = valeurTopic(msg.topics, "route_state");

  majBadgeChat(chat);
  // Parole ON/OFF : comme la console, tout état hors "off" vaut « ON ».
  surlignerGroupe("groupe-chat", chat === null ? null : (chat === "off" ? "off" : "on"));
  surlignerGroupe("groupe-persona", persona);

  majBadgeEtat("scene-etat-route", LIBELLE_ETAT_ROUTE, route, route === "on");
  surlignerGroupe("groupe-route", route);

  afficherEtatRegisseur(valeurTopic(msg.topics, "rehearsal/state"));

  const camera = valeurTopic(msg.topics, "camera_state");
  const source = valeurTopic(msg.topics, "camera_source_state");
  // Source inconnue : libellés webcam (historique, la vision n'a rien dit d'autre).
  majBadgeEtat("scene-etat-camera", LIBELLE_ETAT_CAMERA[source] || LIBELLE_ETAT_CAMERA.webcam,
               camera, camera === "on");
  surlignerGroupe("groupe-camera", camera);
  // Coupée : texte « caméra coupée » par-dessus, au lieu de la dernière image figée.
  // État inconnu (null) : on ne masque rien, la webcam n'a pas dit qu'elle était coupée.
  $("perception-coupee").hidden = camera !== "off";

  afficherSourceCamera(source, valeurTopic(msg.topics, "camera_sources"));
}

// Source des images de la perception : surbrillance d'après l'état RÉEL, titre du panneau,
// et bouton Gazebo visible seulement si la vision annonce "gazebo". Liste absente ou
// illisible = webcam seule (on ne propose jamais une source que personne n'a annoncée).
// Panneau perception masqué en source Gazebo : il répéterait exactement la caméra
// Gazebo du dessus (remarque de David, 31/10) ; il ne sert qu'en source webcam.
let perceptionAnnoncee = false;
let sourceCourante = null;

function majVisibilitePerception() {
  $("scene-perception").hidden = !perceptionAnnoncee || sourceCourante === "gazebo";
  majVuePrincipale();
}

function afficherSourceCamera(source, brutSources) {
  sourceCourante = source;
  majVisibilitePerception();
  let sources = [];
  try {
    const lue = brutSources === null ? [] : JSON.parse(brutSources);
    sources = Array.isArray(lue) ? lue : [];
  } catch (e) {
    logErreur("sources de caméra illisibles");
  }
  $("bouton-source-gazebo").hidden = !sources.includes("gazebo");
  surlignerGroupe("groupe-source", source);
  // Source inconnue (null) : titre historique « (webcam) », la vision n'a rien dit d'autre.
  $("perception-source").textContent = LIBELLE_SOURCE[source] || LIBELLE_SOURCE.webcam;
}

// rehearsal/state : JSON {"seance", "arret_vocal", …} du régisseur. Illisible ou absent
// = badges « inconnu » (régisseur pas lancé), jamais un état inventé.
function afficherEtatRegisseur(brut) {
  let etat = null;
  try {
    etat = brut === null ? null : JSON.parse(brut);
  } catch (e) {
    logErreur("état de séance illisible");
  }
  const seance = etat !== null && typeof etat === "object" ? etat.seance : null;
  state.seance = typeof seance === "string" ? seance : null;   // lu par le GO (scene_jeu.js)
  majBadgeEtat("scene-etat-seance", LIBELLE_ETAT_SEANCE, typeof seance === "string" ? seance : null,
               seance === "en_cours");
  $("scene-arret-vocal").hidden = !(etat !== null && typeof etat === "object" && etat.arret_vocal === true);
}

// --- Oreille de Didier : branchement (chat_audio_chain) + entendu (chat_hearing) ---

// Ordre = chemin du son ; libellés lisibles. Une clé absente du message est sautée.
const CHAINE = [
  ["micro", "Micro"], ["attenuation_micro", "Atténuation micro"],
  ["detection_parole", "Détection de parole"], ["transcription", "Transcription"],
  ["repli", "Repli"], ["reponse", "Réponse"], ["voix", "Voix"], ["sortie", "Sortie"],
];
const ENTENDU_MAX = 8;
let derniereChaine = null;

function afficherChaine(brut) {
  if (brut === null || brut === derniereChaine) {
    return;
  }
  derniereChaine = brut;
  let chaine;
  try {
    chaine = JSON.parse(brut);
  } catch (e) {
    logErreur("branchement illisible");
    return;
  }
  const corps = $("scene-chaine");
  corps.replaceChildren();
  for (const [cle, libelle] of CHAINE) {
    if (chaine[cle] === null || chaine[cle] === undefined) {
      continue;
    }
    const tr = document.createElement("tr");
    const a = document.createElement("td");
    a.className = "label";
    a.textContent = libelle;
    const b = document.createElement("td");
    b.textContent = cle === "attenuation_micro" ? "× " + chaine[cle] : String(chaine[cle]);
    tr.append(a, b);
    corps.appendChild(tr);
  }
}

function ajouterEntendu(h) {
  if (h === null || typeof h !== "object" || typeof h.entendu !== "string") {
    logErreur("tour d'écoute illisible");
    return;
  }
  compterJetes(h);
  const garde = h.verdict === "gardé";
  const li = document.createElement("li");
  li.className = "scene-entendu-" + (garde ? "garde" : "jete");
  const tete = document.createElement("span");
  tete.className = "scene-msg-role";
  const duree = h.stt_ms === null || h.stt_ms === undefined ? "" : " · " + h.stt_ms + " ms";
  // S0 (25/11) : pour un énoncé jeté, sa durée et sa crête (silence, bruit ou voix incomprise).
  const niveau = typeof h.crete === "number"
    ? " · énoncé " + (h.duree_ms / 1000).toFixed(1) + " s, crête " + h.crete
      + (h.jetes_de_suite > 1 ? " · " + h.jetes_de_suite + " de suite" : "")
    : "";
  tete.textContent = new Date().toLocaleTimeString() + " · " + h.moteur + duree + " · " + h.verdict + niveau;
  const texte = document.createElement("span");
  // textContent : le texte vient du micro, jamais interprété comme du HTML.
  texte.textContent = h.entendu === "" ? "(rien)" : "« " + h.entendu + " »";
  li.append(tete, texte);
  const liste = $("scene-entendu");
  liste.prepend(li);   // le plus récent en haut
  while (liste.children.length > ENTENDU_MAX) {
    liste.lastChild.remove();
  }
  const badge = $("scene-oreille-moteur");
  badge.textContent = h.moteur;
  badge.className = "badge " + (h.moteur === "distant" ? "badge-on" : "badge-off");
}

liaison.surEtat = (msg) => {
  afficherEtatScene(msg);
  afficherChaine(valeurTopic(msg.topics, "chat_audio_chain"));
  afficherJeu(msg);
  afficherMission(msg);
  afficherCorpsSur(msg);
  afficherAppareils(msg.appareils);
  // Bandes LED (lot I0) : le `state` resynchronise (page ouverte en cours de jeu) ; les
  // changements arrivent aussitôt par le message `lumieres`.
  if (msg.lumieres) {
    recevoirLumieres(msg.lumieres);
  }
};
