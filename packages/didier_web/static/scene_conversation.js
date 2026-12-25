"use strict";
/*
 * Conversation (flux chat_transcript), saisies (texte soufflé, consigne) et ticket
 * « Noter un problème » ; le crochet ack/err de la page.
 * Découpé de scene.js (L5-7c, D11) ; carte des fichiers et ordre de chargement en tête de scene.js.
 */

// --- Conversation : flux chat_transcript ------------------------------------------

function ajouterReplique(replique) {
  // Contrat : {"role": "david"|"didier", "text": …, "t_ms": …}. Autre chose =
  // bug du publieur : on le dit dans le journal d'erreurs au lieu de l'avaler.
  // On ne recopie JAMAIS le texte d'une réplique refusée : ce qui n'est pas
  // une réplique de David ou de Didier n'a rien à faire à l'écran.
  if (replique === null || typeof replique !== "object"
      || !Object.hasOwn(ROLES, replique.role) || typeof replique.text !== "string") {
    logErreur("réplique ignorée (rôle : "
        + JSON.stringify(replique === null || typeof replique !== "object" ? null : replique.role) + ")");
    return;
  }
  const role = document.createElement("span");
  role.className = "scene-msg-role";
  // Heure de RÉCEPTION (le serveur ne porte pas d'horloge murale fiable).
  role.textContent = ROLES[replique.role] + " · " + new Date().toLocaleTimeString();
  // textContent, jamais innerHTML : le texte vient du LLM / du micro, un payload
  // contenant du HTML ne doit pas pouvoir s'injecter dans la page.
  const texte = document.createElement("span");
  texte.textContent = replique.text;
  const li = document.createElement("li");
  li.className = "scene-msg scene-msg-" + replique.role;
  li.append(role, texte);

  const fil = $("scene-fil");
  // Mesuré AVANT l'ajout : après, la hauteur a déjà grandi.
  const alaFin = fil.scrollHeight - fil.scrollTop - fil.clientHeight < FIL_BAS_PX;
  fil.appendChild(li);
  while (fil.children.length > FIL_MAX) {
    fil.firstChild.remove();
  }
  if (alaFin) {
    fil.scrollTop = fil.scrollHeight;
  }
}

liaison.surFeed = (msg) => {
  if (msg.topic === "chat_transcript") {
    ajouterReplique(msg.msg);
  } else if (msg.topic === "chat_hearing") {
    ajouterEntendu(msg.msg);
  } else if (msg.topic === "jeu/journal") {
    ajouterLigneJeu(msg.msg);
  } else if (msg.topic === "chat_situation") {
    afficherSituation(msg.msg);
  } else if (msg.topic === "chat_prompt") {
    afficherPrompt(msg.msg);
  } else if (msg.topic === "rehearsal/journal") {
    ajouterEvenementRegisseur(msg.msg);
  } else if (msg.topic === "data_edit_result") {
    surVerdictEdition(msg.msg);
  } else if (msg.topic === "validation_sim") {
    surVerdictPorte(msg.msg);
    surVerdictBug(msg.msg);
  } else if (msg.topic === "roues_refusees") {
    surRouesRefusees(msg.msg);
  }
};

// --- Saisies : texte soufflé, consigne de jeu --------------------------------------

// Même mécanique que le bouton catalogue : le flash vient de l'ack serveur.
function envoyerSaisie(topic, valeur, bouton) {
  envoyerCmd(topic, valeur);
  state.attenteAck[topic] = bouton;
  state.dernierBouton = bouton;
}

$("scene-form-texte").addEventListener("submit", (event) => {
  event.preventDefault();
  const champ = $("scene-texte");
  const texte = champ.value.trim();
  if (!state.isWriter || texte === "") {
    return;
  }
  envoyerSaisie("chat_text", texte, event.currentTarget.querySelector("button"));
  champ.value = "";
});

$("scene-form-consigne").addEventListener("submit", (event) => {
  event.preventDefault();
  const texte = $("scene-consigne").value.trim();
  if (!state.isWriter || texte === "") {
    return;
  }
  // Le champ GARDE le texte posé : c'est la seule mémoire de la consigne active
  // (la page ne la relit pas, cf. l'en-tête).
  envoyerSaisie("chat_instruction", texte, event.currentTarget.querySelector("button"));
});

$("scene-consigne-lever").addEventListener("click", () => {
  if (!state.isWriter) {
    return;
  }
  // "" = consigne levée (contrat chat_instruction).
  envoyerSaisie("chat_instruction", "", $("scene-consigne-lever"));
  $("scene-consigne").value = "";
});

// --- Ticket « Noter un problème » (08/11) ------------------------------------------
// Hors whitelist et SANS la main : pas de garde isWriter ici, volontairement. Le champ
// n'est vidé qu'à l'ack (fichier réellement écrit) : sur un err, le texte reste pour
// réessayer au lieu d'être perdu.
let ticketEnAttente = false;
$("form-ticket").addEventListener("submit", (event) => {
  event.preventDefault();
  const texte = $("ticket-texte").value.trim();
  if (texte === "") {
    return;
  }
  const bouton = event.currentTarget.querySelector("button");
  state.attenteAck.ticket = bouton;
  state.dernierBouton = bouton;
  ticketEnAttente = true;
  envoyer({ type: "ticket", texte: texte });
});

function viderTicketSiAcquitte(msg) {
  if (ticketEnAttente && msg.type === "ack" && msg.topic === "ticket") {
    $("ticket-texte").value = "";
    ticketEnAttente = false;
  } else if (ticketEnAttente && msg.type === "err") {
    ticketEnAttente = false;
  }
}

// Un seul crochet ack/err pour la page : le ticket, puis l'éditeur (L1d-3).
liaison.surReponse = (msg) => {
  viderTicketSiAcquitte(msg);
  surReponseEditeur(msg);
  surReponseRearmer(msg);
};
