"use strict";
/*
 * Coulisses (18/11) : metteur en scène + régisseur, LECTURE SEULE.
 * Découpé de scene.js (L5-7c, D11) ; carte des fichiers et ordre de chargement en tête de scene.js.
 */

// --- Coulisses (18/11) : metteur en scène + régisseur, LECTURE SEULE -------------------
// Décision de David du 18/11 : il voit ce que produisent le metteur en scène
// intérieur (chat_situation, chat_prompt en flux ; mission_state latché dans
// `state`) et le régisseur de la répétition (rehearsal/journal, SIM-ONLY, flux).
// Le panneau est ouvert par défaut ; l'état ouvert/fermé est mémorisé : le replier
// permet de s'entraîner à l'aveugle. Tout passe par textContent (les textes
// viennent d'un LLM) ; rien ici n'écrit vers le robot.

const CLE_COULISSES_OUVERT = "sceneCoulissesOuvert";
const COULISSES_JOURNAL_MAX = 30;
const COULISSES_SILENCE_MS = 5000;   // tableau republié à 1 Hz : au-delà, le metteur en scène est muet
const COULISSES_COMPACT_MAX = 120;   // longueur d'un payload sans libellé dédié
// Critères de mission (didier_vision.ai.mission.CRITERIA) -> libellé affiché.
const LIBELLE_CRITERES = { love: "amour", tenderness: "tendresse", friendship: "amitié",
                           speed: "vitesse", strong: "force" };
// texte/changeA : dernier tableau et heure de son dernier CHANGEMENT ; recuA : heure
// de la dernière réception (même sans changement) ; missionBrut : dernier payload rendu.
const coulisses = { texte: null, changeA: 0, recuA: 0, missionBrut: null };

function installerCoulisses() {
  const boite = $("scene-coulisses");
  if (localStorage.getItem(CLE_COULISSES_OUVERT) === "0") {
    boite.open = false;
  }
  boite.addEventListener("toggle", () => {
    localStorage.setItem(CLE_COULISSES_OUVERT, boite.open ? "1" : "0");
  });
  setInterval(majAgeSituation, 1000);
}

// « [Titre] contenu » -> <div><strong>[Titre]</strong> contenu</div> ; une ligne sans
// titre reste du texte simple.
function ligneSection(ligne) {
  const div = document.createElement("div");
  const m = /^(\[[^\]]+\])\s*(.*)$/.exec(ligne);
  if (m === null) {
    div.textContent = ligne;
    return div;
  }
  const titre = document.createElement("strong");
  titre.textContent = m[1];
  div.append(titre, " " + m[2]);
  return div;
}

// Contrat chat_situation : {"text": sections séparées par des retours ligne, "t_ms"}.
// Republié à 1 Hz sans changement : on ne reconstruit le DOM que si le texte change.
function afficherSituation(sit) {
  if (sit === null || typeof sit !== "object" || typeof sit.text !== "string") {
    logErreur("tableau de situation illisible");
    return;
  }
  const maintenant = Date.now();
  coulisses.recuA = maintenant;
  if (sit.text !== coulisses.texte) {
    coulisses.texte = sit.text;
    coulisses.changeA = maintenant;
    const lignes = sit.text.split("\n").filter((l) => l.trim() !== "");
    const zone = $("coulisses-situation");
    if (lignes.length === 0) {
      zone.textContent = "tableau de situation vide";
    } else {
      zone.replaceChildren(...lignes.map(ligneSection));
    }
  }
  majAgeSituation();
}

// L'âge est celui du dernier CHANGEMENT ; si plus rien n'arrive, on le dit (un
// tableau figé ne doit pas passer pour un tableau frais).
function majAgeSituation() {
  if (coulisses.texte === null) {
    return;
  }
  const maintenant = Date.now();
  let texte = "tableau modifié il y a " + Math.floor((maintenant - coulisses.changeA) / 1000) + " s";
  if (maintenant - coulisses.recuA > COULISSES_SILENCE_MS) {
    texte += " — plus de nouvelles du metteur en scène depuis "
        + Math.floor((maintenant - coulisses.recuA) / 1000) + " s";
  }
  $("coulisses-age").textContent = texte;
}

// Contrat chat_prompt : {"direction", "raison"} (tour spontané). Horodaté à la réception.
function afficherPrompt(prompt) {
  if (prompt === null || typeof prompt !== "object" || typeof prompt.direction !== "string") {
    logErreur("prise de parole spontanée illisible");
    return;
  }
  $("coulisses-prompt").textContent = "prise de parole spontanée à " + new Date().toLocaleTimeString()
      + " : " + prompt.direction + (prompt.raison ? " — raison : " + prompt.raison : "");
}

// mission_state (latché, lu dans `state` toutes les 2 s) : {"destination",
// "criteres": {nom: {"valeur","par","guide"} | null}, "guides": [{"nom",
// "signalement","guide"}], "indication"} (MissionState.to_dict). Reconstruit
// seulement si le payload change.
function afficherMission(msg) {
  const brut = valeurTopic(msg.topics, "mission_state");
  if (brut === null || brut === coulisses.missionBrut) {
    return;
  }
  const m = lireJson(brut);
  if (m === null || typeof m !== "object") {
    return;
  }
  coulisses.missionBrut = brut;
  const lignes = ["Mission : trouver " + (m.destination || "?")];
  Object.entries(m.criteres || {}).forEach(([nom, v]) => {
    const libelle = LIBELLE_CRITERES[nom] || nom;
    lignes.push(v && typeof v === "object"
      ? "✔ " + libelle + " : « " + v.valeur + " » (par " + v.par + ", guide n°" + v.guide + ")"
      : "· " + libelle + " : à trouver");
  });
  if (Array.isArray(m.guides) && m.guides.length > 0) {
    lignes.push("Guides : " + m.guides.map((g) => g.nom + (g.signalement ? " (" + g.signalement + ")" : "")).join(", "));
  }
  if (m.indication) {
    lignes.push("Dernière indication : " + m.indication);
  }
  $("coulisses-mission").replaceChildren(...lignes.map((l, i) => {
    const div = document.createElement("div");
    div.textContent = l;
    if (i === 0) {
      div.className = "coulisses-mission-titre";
    }
    return div;
  }));
}

function compact(payload) {
  const texte = JSON.stringify(payload);
  return texte.length > COULISSES_COMPACT_MAX ? texte.slice(0, COULISSES_COMPACT_MAX) + "…" : texte;
}

// Types fréquents du journal du régisseur -> phrase française ; les autres : type
// brut + payload compact. Les champs viennent de director_node.py (log(...)).
function libelleEvenement(type, p) {
  const bug = (p.id || "?") + " (" + (p.type || "?") + ")";
  const avec = (base, suite) => (suite ? base + " — " + suite : base);
  switch (type) {
    case "fault_start":
      return "BUG " + bug + (typeof p.text === "string" ? " : « " + p.text + " »" : "");
    case "fault_stop":
      return avec("fin du bug " + bug, p.closed_by ? "fermé par " + p.closed_by : "");
    case "fault_skip":
      return "bug " + bug + " sauté";
    case "fault_error":
      return avec("ERREUR sur le bug " + bug, p.error);
    case "poi_enter":
      return "arrive à « " + p.poi + " »";
    case "poi_exit":
      return "quitte « " + p.poi + " »";
    case "poi_enter_ignored":
      return avec("arrivée à « " + p.poi + " » ignorée", p.reason);
    case "lubie_skipped":
      return avec("lubie sautée à « " + p.poi + " »", p.reason);
    case "scenario_start":
      return "scénario « " + p.name + " » démarré (graine " + p.seed + ")";
    case "scenario_end":
      return "scénario terminé" + (p.status === undefined ? "" : " : " + compact(p.status));
    case "scenario_abort":
      return avec("scénario interrompu", p.cmd);
    case "voice_move":
      return avec("à la voix : " + p.cmd + " → " + p.effect, p.reason);
    case "aller_voir":
      return avec("aller voir « " + p.objet + " » → " + p.effect, p.reason);
    case "goto_result":
      return avec("manœuvre « " + (p.name || "?") + " » : " + p.result, p.reason);
    default:
      return type + " " + compact(p);
  }
}

// Contrat rehearsal/journal : {"type", "payload", "t_ms"}. Plus récent EN BAS ; on
// suit le bas seulement si l'on y était (comme le fil de conversation).
function ajouterEvenementRegisseur(ev) {
  if (ev === null || typeof ev !== "object" || typeof ev.type !== "string") {
    logErreur("événement du régisseur illisible");
    return;
  }
  const p = ev.payload !== null && typeof ev.payload === "object" ? ev.payload : {};
  const heure = new Date(Number.isFinite(ev.t_ms) ? ev.t_ms : Date.now()).toLocaleTimeString();
  const li = document.createElement("li");
  // Classes tirées d'une liste fermée, jamais du type reçu.
  if (ev.type === "fault_start") {
    li.className = "coulisses-bug";
  } else if (ev.type === "fault_error") {
    li.className = "coulisses-erreur";
  }
  li.textContent = heure + " · " + libelleEvenement(ev.type, p);
  const liste = $("coulisses-journal");
  const alaFin = liste.scrollHeight - liste.scrollTop - liste.clientHeight < FIL_BAS_PX;
  liste.appendChild(li);
  while (liste.children.length > COULISSES_JOURNAL_MAX) {
    liste.firstChild.remove();
  }
  if (alaFin) {
    liste.scrollTop = liste.scrollHeight;
  }
}
