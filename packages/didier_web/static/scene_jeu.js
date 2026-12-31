"use strict";
/*
 * Panneau « Jeu » (sélecteur de jeu, lot A1, sim seulement) : intention, paire STOP / GO,
 * jauges, journal, envoi des ordres (gros STOP compris), battement de présence.
 * Découpé de scene.js (L5-7c, D11) ; carte des fichiers et ordre de chargement en tête de scene.js.
 */

// --- Panneau « Jeu » : le sélecteur de jeu (lot A1, SIM-ONLY) ------------------------
// Contrat : theatre-robot/packages/didier_jeu/README.md. L'intention arrive par `state`
// (toutes les 2 s, latchée côté sélecteur) : la barre de temps se décompte ICI entre
// deux états, sur reste_ms. Le journal arrive par le flux (une ligne par message).

const JEU_JOURNAL_MAX = 20;
const SUIVEUR_MUET_S = 3;       // theatre_contrats.suivi.PEREMPTION_S (égalité gravée en test)
const JEU_PRESENCE_MS = 500;   // battement « presence » : 2 Hz (spec A1 §4)
const JAUGES = [["ennui", "ennui"], ["curiosite", "curiosité"], ["lubie", "lubie"],
                ["fatigue", "fatigue"], ["pression_route", "pression de route"]];
// Actions du sélecteur (jeu/intention) -> ce que David lit ; une action inconnue paraît sans ses « _ ».
const LIBELLE_ACTIONS = { rien: "Rien de spécial", accueil: "Accueille", aller_voir: "Va voir", approcher: "S'approche",
                          bouche: "Fait ce que tu dis", bug: "Joue un bug", degrade: "Mode dégradé", lubie: "Suit une lubie",
                          regarder: "Regarde", repartir: "Repart sur sa route", spontanee: "Prend la parole" };
// Les causes d'une impro éteinte SANS que David l'ait demandé (theatre_contrats.impro.CAUSES) : le bouton
// les dit ; « demarrage » et « cmd » n'apprennent rien.
const CAUSES_IMPRO = { sans_superviseur: "personne ne surveille", e_stop: "arrêt d'urgence", corps_sur: "corps verrouillé" };
// Témoin hors DOM : l'ack d'un battement flashe CET élément, pas le badge
// d'écriture (sinon il clignoterait deux fois par seconde).
const temoinPresence = document.createElement("span");
// total : premier reste_ms vu pour une échéance (fin_prevue_ms) = durée de la
// barre ; l'intention ne porte pas la durée totale de l'action.
const jeu = { intention: null, recuA: 0, piste: null, objets: "", fin: null, total: 1, impro: null, improAttente: null };
// État du corps (lot S2a, 27/11) : corps/etat, latché, republié par le sélecteur au plus tard
// toutes les 2 s, et son `t_ms` change à chaque publication. Le `state` du pont arrive toutes
// les 2 s : un brut inchangé depuis CORPS_MUET_MS (péremption de 3 s du contrat + une période du
// state) veut dire un écrivain mort -> la phrase du contrat pour l'état inconnu, jamais l'ancienne.
const CORPS_MUET_MS = 5000;
const CORPS_INCONNU = "Tu ne sais pas où en est ton corps.";
const corps = { brut: null, vuA: 0 };
// L'accusé du gros STOP (T56, décisions de David du 05/12) : la COULEUR du bouton le dit, le message
// envoyé ne change pas. Rouge au repos ; cliqué avec un jeu vivant (corps/etat frais, la fraîcheur
// de la ligne « Corps »), il CLIGNOTE tant qu'aucune jeu/intention reçue APRÈS le clic (un brut neuf :
// son t_ms change à chaque publication) ne dit `verrou` vrai (le verrou de David), sans limite de
// temps ; au-delà de CORPS_MUET_MS (le state ne passe que toutes les 2 s), le texte sous la paire dit
// STOP_NON_RECU. Sans jeu vivant au clic : aucun cycle (il reste rouge), et un cycle en cours n'est ni
// relancé ni fermé. Accusé : GRIS jusqu'à une intention à `verrou` faux (Didier repart : rouge) ;
// corps/etat muet, rouge. L'accusé, un GO envoyé d'ici ou un nouveau STOP avec un jeu vivant
// ferment le cycle.
// « Suis-moi » (spec-suiveur-sim.md §3) : le clic coupe la route et demande le suivi, ensemble. C'est
// person_follower qui attend la route coupée (`attente`) : la page ne retient aucune demande, un STOP
// d'où qu'il vienne n'a donc rien à annuler ici. `suivi` : le dernier follow_state lu.
let suivi = null;
let suiveurMuet = false;
// Un `state` parti juste AVANT l'effet du clic dit encore `off` : pendant ce délai (un state toutes les 2 s),
// il ne compte pas, et recliquer arrête Didier au lieu de redemander un suivi déjà en route.
const DEMANDE_FRAICHE_MS = 3000;
let suiviDemandeA = -Infinity;
const STOP_NON_RECU = "STOP non reçu · retente";
const stopJeu = { etat: null, depuis: 0, brut: null, intentionVue: null, paireTexte: "" };

function lireJson(brut) {
  try {
    return brut === null ? null : JSON.parse(brut);
  } catch (e) {
    return null;
  }
}

function afficherJeu(msg) {
  const brutIntention = valeurTopic(msg.topics, "jeu/intention");
  const intention = lireJson(brutIntention);
  if (intention !== null && typeof intention === "object") {
    jeu.intention = intention;
    jeu.recuA = Date.now();
    if (intention.fin_prevue_ms !== jeu.fin) {
      jeu.fin = intention.fin_prevue_ms;
      jeu.total = Math.max(1, intention.reste_ms || 1);
    }
    const action = String(intention.action || "—");
    $("jeu-action").textContent = LIBELLE_ACTIONS[action] || action.replaceAll("_", " ");
    $("jeu-cible").textContent = intention.cible ? "→ " + intention.cible : "";
    $("jeu-pourquoi").textContent = intention.pourquoi || "";
    $("jeu-pourquoi").title = intention.pourquoi || "";   // la ligne est tronquée
    $("jeu-verrou").hidden = intention.verrou !== true;
    $("jeu-proposition").hidden = !intention.proposition;
    afficherJauges(intention.jauges || {});
  }
  afficherCorps(valeurTopic(msg.topics, "corps/etat"));
  afficherImpro(lireJson(valeurTopic(msg.topics, "jeu/impro_state")));
  afficherPaire(msg.jeu_paire);
  suivreStopJeu(brutIntention);
  // Republié chaque seconde : trop vieux, le suiveur est mort, son dernier « on » ne vaut plus rien (T236).
  const suiveur = msg.topics.follow_state;
  suiveurMuet = Boolean(suiveur) && suiveur.age_s > SUIVEUR_MUET_S;
  suivreSuivi(suiveurMuet ? null : valeurTopic(msg.topics, "follow_state"));
  // Le texte de person_follower, tel quel.
  $("suivi-info").textContent = suiveurMuet ? "le suiveur ne répond plus" : valeurTopic(msg.topics, "follow_info") || "";
  const brutObjets = valeurTopic(msg.topics, "rehearsal/objects");
  if (brutObjets !== null && brutObjets !== jeu.objets) {
    jeu.objets = brutObjets;
    remplirCibles();
  }
}

function afficherImpro(etat) {
  // STOP IMPRO (28/12) : l'état vient du SÉLECTEUR (jeu/impro_state), jamais du clic. Jamais reçu,
  // illisible, ou jeu muet (fraîcheur de la ligne « Corps ») : « ? ».
  const dit = corpsFrais() && etat !== null && typeof etat === "object" ? etat.impro : null;
  jeu.impro = dit === "on" || dit === "off" ? dit : null;
  if (jeu.improAttente !== null && jeu.improAttente.voulu === jeu.impro) {
    jeu.improAttente = null;
  }
  const cause = jeu.impro === "off" && Object.hasOwn(CAUSES_IMPRO, etat.cause) ? " · " + CAUSES_IMPRO[etat.cause] : "";
  $("impro").textContent = "IMPRO " + (jeu.impro === null ? "?" : jeu.impro === "on" ? "ALLUMÉE" : "ÉTEINTE") + cause;
  $("impro").classList.toggle("impro-allumee", jeu.impro === "on");
}

function basculerSuivi() {
  $("suis-moi").blur();   // sinon Espace, plus tard, le rebasculerait
  if (!state.isWriter) {
    return;
  }
  // Muet, il roule peut-être encore : un clic ne peut que l'arrêter, jamais laisser un départ dans sa file.
  if (suiveurMuet || suivi === "on" || suivi === "attente") {
    suiviDemandeA = -Infinity;
    envoyerSaisie("follow", "off", $("suis-moi"));
    return;
  }
  envoyerSaisie("route", "off", $("suis-moi"));
  envoyerSaisie("follow", "on", $("suis-moi"));
  suivi = "attente";   // un second clic arrête, jamais un second départ
  suiviDemandeA = Date.now();
}

function suivreSuivi(etat) {
  // Appelé à chaque state. Le bouton montre l'état publié par person_follower, jamais le clic.
  suivi = etat === "off" && Date.now() - suiviDemandeA < DEMANDE_FRAICHE_MS ? "attente" : etat;
  $("suis-moi").classList.toggle("en-cours", etat === "on");
  $("suis-moi").textContent = etat === "attente" ? "Suis-moi (attente)" : "Suis-moi";
}

function afficherPaire(paire) {
  // Grande paire STOP / GO (L4c) : AFFICHAGE SEUL, jugé par le pont (paire_jeu.py) sur corps/etat
  // et rehearsal/state. STOP allumé = retenu par David jusqu'au GO ; GO allumé = en route ou en geste ;
  // aucune allumée = pas de retour du robot, séance pas lancée, retenu par le corps sûr (T59) ou
  // arrêté par Didier (09/12, le texte dit sa raison). Ni l'envoi ni le STOP n'en dépendent.
  const allume = paire && typeof paire === "object" ? paire.allume : null;
  document.querySelector(".jeu-stop").classList.toggle("jeu-allume", allume === "stop");
  document.querySelector(".jeu-go").classList.toggle("jeu-allume", allume === "go");
  $("jeu-paire").textContent = paire && typeof paire.texte === "string" ? paire.texte : "";
  stopJeu.paireTexte = $("jeu-paire").textContent;
}

function corpsFrais() {
  return corps.brut !== null && Date.now() - corps.vuA <= CORPS_MUET_MS;
}

function ouvrirStopJeu() {
  // T56 : un clic sur le gros STOP ouvre (ou relance) le cycle, avec un jeu vivant seulement. Sans
  // lui, rien ne change (N1, seconde relecture : un STOP « retente » parti lui aussi dans le vide ne
  // ferme pas l'alarme en cours ; sans cycle, il n'en ouvre pas).
  if (corpsFrais()) {
    Object.assign(stopJeu, { etat: "attente", depuis: Date.now(), brut: stopJeu.intentionVue });
  }
  peindreStopJeu();
}

function fermerStopJeu() {
  // T56 : GO envoyé d'ici, le cycle se ferme.
  stopJeu.etat = null;
  peindreStopJeu();
}

function suivreStopJeu(brut) {
  // T56 : appelé à chaque state, avec le brut de jeu/intention de ce state (null : absent).
  const lue = lireJson(brut);
  const verrou = lue !== null && typeof lue === "object" ? lue.verrou : undefined;
  if (stopJeu.etat === "attente" && brut !== null && brut !== stopJeu.brut && verrou === true) {
    stopJeu.etat = "accuse";
  } else if (stopJeu.etat === "accuse" && verrou === false) {
    stopJeu.etat = null;
  }
  if (brut !== null) {
    stopJeu.intentionVue = brut;
  }
  peindreStopJeu();
}

function peindreStopJeu() {
  const bouton = document.querySelector(".jeu-stop");
  bouton.classList.toggle("jeu-stop-attente", stopJeu.etat === "attente");
  bouton.classList.toggle("jeu-stop-accuse", stopJeu.etat === "accuse" && corpsFrais());
  const nonRecu = stopJeu.etat === "attente" && Date.now() - stopJeu.depuis > CORPS_MUET_MS;
  $("jeu-paire").textContent = nonRecu ? STOP_NON_RECU : stopJeu.paireTexte;
}

function afficherCorps(brut) {
  // « Corps : <phrase> » (spec S2 §2) : la phrase telle quelle, par textContent. Jamais reçu, ou
  // muet : l'état inconnu (une page ouverte avant le sélecteur ne doit rien inventer).
  if (brut !== null && brut !== corps.brut) {
    corps.brut = brut;
    corps.vuA = Date.now();
  }
  const e = lireJson(corps.brut);
  const frais = e !== null && typeof e === "object" && typeof e.phrase === "string"
    && Date.now() - corps.vuA <= CORPS_MUET_MS;
  const ligne = $("jeu-corps");
  ligne.textContent = "Corps : " + (frais ? e.phrase : CORPS_INCONNU);
  ligne.title = frais ? (e.marche || "") + " · " + (e.cause || "") : "corps/etat muet ou jamais reçu";
}

function afficherJauges(jauges) {
  // Une rangée de mini-barres : libellé au-dessus, valeur exacte en infobulle.
  const boite = $("jeu-jauges");
  boite.replaceChildren();
  for (const [cle, libelle] of JAUGES) {
    const v = typeof jauges[cle] === "number" ? clamp(jauges[cle], 0, 1) : 0;
    const cas = document.createElement("div");
    cas.className = "jeu-jauge-case";
    cas.title = libelle + " : " + v.toFixed(2);
    const nom = document.createElement("span");
    nom.textContent = libelle;
    const barre = document.createElement("div");
    barre.className = "jeu-jauge";
    const plein = document.createElement("div");
    plein.style.width = Math.round(v * 100) + "%";
    barre.appendChild(plein);
    cas.append(nom, barre);
    boite.appendChild(cas);
  }
}

// Cibles de « va là » : la dernière piste née (journal) puis les objets du régisseur.
function remplirCibles() {
  const choix = $("jeu-cible-va-la");
  const garde = choix.value;
  choix.replaceChildren();
  const ajouter = (valeur, libelle) => {
    const o = document.createElement("option");
    o.value = valeur;
    o.textContent = libelle;
    choix.appendChild(o);
  };
  if (jeu.piste) {
    ajouter(jeu.piste, "piste " + jeu.piste);
  }
  const objets = lireJson(jeu.objets);
  (Array.isArray(objets) ? objets : []).forEach((o) => {
    if (o && typeof o.name === "string") {
      ajouter(o.name, o.name + (o.desc && o.desc !== o.name ? " (" + o.desc + ")" : ""));
    }
  });
  if ([...choix.options].some((o) => o.value === garde)) {
    choix.value = garde;
  }
}

function ajouterLigneJeu(ligne) {
  // Contrat : ligne du journal boîte noire {t_mono_ms, type, payload{pourquoi…}}.
  if (ligne === null || typeof ligne !== "object" || typeof ligne.type !== "string"
      || ligne.payload === null || typeof ligne.payload !== "object") {
    logErreur("ligne de journal du jeu illisible");
    return;
  }
  const p = ligne.payload;
  if (ligne.type === "naissance_piste" && typeof p.piste === "string") {
    jeu.piste = p.piste;
    remplirCibles();
  }
  const li = document.createElement("li");
  li.className = "jeu-" + ligne.type;
  const quoi = [ligne.type, p.action, p.cible].filter((x) => typeof x === "string" && x).join(" ");
  li.textContent = quoi + " — " + (p.pourquoi || "");
  const liste = $("jeu-journal");
  liste.prepend(li);
  while (liste.children.length > JEU_JOURNAL_MAX) {
    liste.lastChild.remove();
  }
}

function envoyerJeu(cmd, bouton) {
  if (cmd !== "stop" && !state.isWriter) {
    return;
  }
  if (cmd === "stop") {
    // Gros STOP (28/11) : roues d'abord, côté serveur (Twist nul, animation=false,
    // jeu/console stop, puis audio stop) — un seul message, jamais trois composés ici. Un GO console relance.
    envoyer({ type: "scene_stop" });
    state.attenteAck.scene_stop = bouton;
    state.dernierBouton = bouton;
    return;
  }
  if (cmd === "go" && (state.seance === "attente" || state.seance === "terminee")) {
    // Décision 7 de l'étude UX télécommande (29/11) : GO lance la séance qui ne tourne pas, comme la
    // télécommande (telecommande_core/logique.py, _a_go) ; plus de bouton « Démarrer » à part
    // (séance du 09/12 : 3e soirée jouée sans séance lancée, lubies et arrêts coupés). « terminee »
    // aussi : sans « Démarrer », c'est le seul moyen de relancer après Finir ou le STOP de la régie
    // (le régisseur rejoue alors la séance, director_node._start). Copie de
    // theatre_contrats.seance.LANCEES_PAR_GO, la règle de la télécommande aussi (T114, vérifiée par
    // telecommande_core/test/test_contrat_noeud.py).
    envoyerCmd("rehearsal/cmd", "start");
  }
  const ordre = { cmd: cmd, presence: true };
  if (cmd === "va_la") {
    ordre.cible = $("jeu-cible-va-la").value;
    if (!ordre.cible) {
      logErreur("va là : aucune cible (ni piste vue ni objet connu)");
      return;
    }
  } else if (cmd === "ignore" && jeu.intention && jeu.intention.cible) {
    ordre.cible = jeu.intention.cible;
  }
  envoyerSaisie("jeu/console", ordre, bouton);
}

document.querySelectorAll(".jeu-bouton").forEach((bouton) => {
  bouton.addEventListener("click", () => envoyerJeu(bouton.dataset.jeu, bouton));
});
// Pas un « .jeu-bouton » : un interrupteur, pas un ordre. L'état affiché a jusqu'à 2 s de retard : un clic
// n'allume que si le sélecteur la dit éteinte ET qu'aucune demande n'attend sa confirmation (CORPS_MUET_MS au
// plus : un « on » refusé n'est jamais confirmé). Au doute, il éteint.
$("impro").addEventListener("click", () => {
  if (state.isWriter) {
    const attente = jeu.improAttente !== null && Date.now() - jeu.improAttente.depuis <= CORPS_MUET_MS;
    const voulu = jeu.impro === "off" && !attente ? "on" : "off";
    jeu.improAttente = { voulu: voulu, depuis: Date.now() };
    envoyerSaisie("jeu/impro", voulu, $("impro"));
  }
});
// T56 : l'accusé du gros STOP suit APRÈS l'envoi (écouteurs posés après celui d'envoyerJeu, une
// erreur dans l'un n'arrête pas l'autre), à la même condition qu'envoyerJeu (avoir la main) ; le
// chemin du STOP et celui du GO n'en dépendent pas.
document.querySelector(".jeu-stop").addEventListener("click", () => {
  if (state.isWriter) {
    ouvrirStopJeu();
  }
});
document.querySelector(".jeu-go").addEventListener("click", () => {
  if (state.isWriter) {
    fermerStopJeu();
  }
});
$("suis-moi").addEventListener("click", basculerSuivi);

// Battement : seulement si on a la main, si la répétition est annoncée et si
// l'onglet est VISIBLE (un onglet caché ne surveille rien — spec A1 §5).
setInterval(() => {
  if (!state.isWriter || !state.rehearsal || document.visibilityState !== "visible") {
    return;
  }
  if (!state.attenteAck["jeu/console"]) {
    state.attenteAck["jeu/console"] = temoinPresence;
  }
  envoyerCmd("jeu/console", { presence: true });
}, JEU_PRESENCE_MS);

// Barre de temps : décompte local de reste_ms entre deux `state`.
setInterval(() => {
  const i = jeu.intention;
  const barre = $("jeu-barre-temps");
  if (!i || typeof i.reste_ms !== "number") {
    barre.style.width = "0";
    return;
  }
  const reste = Math.max(0, i.reste_ms - (Date.now() - jeu.recuA));
  barre.style.width = Math.round(clamp(reste / jeu.total, 0, 1) * 100) + "%";
}, 200);

afficherJauges({});
setInterval(peindreStopJeu, 250);   // T56 : STOP_NON_RECU paraît sans attendre le state suivant
