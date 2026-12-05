"use strict";
/*
 * Corps sûr (état + « Réarmer », lot A0-5) et vitesse de la route (sim seulement).
 * Découpé de scene.js (L5-7c, D11) ; carte des fichiers et ordre de chargement en tête de scene.js.
 */

// --- Corps sûr (lot A0-5, 24/11) : état + « Réarmer » ---------------------------------
// corps_sur/etat (latché, JSON du nœud, publié à CHAQUE CHANGEMENT seulement : la page montre
// le dernier état publié, elle ne sait pas si le nœud est mort depuis) :
// {"etat", "cause", "zone", "d_min_m", "vue", "superviseur", "temoin", "terrain"}.
// Libellés : spec A0 §5.5-5.6 (garde.py). Le bouton n'est actif qu'en VERROU et avec la main.

const CORPS_SUR_ETATS = {
  ARME: ["armé", "badge-on"],
  DEMARRAGE: ["démarrage", "badge-off"],
  VERROU: ["VERROU", "badge-alerte"],
  PAUSE_DUREE: ["pause (durée bornée)", "badge-alerte"],
};
const CORPS_SUR_CAUSES = {
  e_stop: "arrêt d'urgence",
  capteur_absent: "lidar absent",
  capteur_perdu: "lidar perdu",
  superviseur_absent: "superviseur absent",
  superviseur_perdu: "superviseur perdu",
  sante_en_cours: "lidar en vérification",
};
// Après un « Réarmer », l'état doit passer ARME : sinon le nœud a refusé (cause encore là).
const CORPS_SUR_VERDICT_MS = 2500;
const corpsSur = { etat: null, demande: null };

function texteCorpsSur(e) {
  const zone = e.zone ? "zone " + e.zone : "";
  const dMin = typeof e.d_min_m === "number" ? "obstacle le plus proche " + e.d_min_m.toFixed(2) + " m" : "rien vu";
  const vues = e.vue && typeof e.vue === "object"
    ? Object.keys(e.vue).filter((k) => e.vue[k] === true) : [];
  return [zone, dMin, "vu : " + (vues.length ? vues.join(", ") : "rien")].filter(Boolean).join(" · ");
}

function afficherCorpsSur(msg) {
  const e = lireJson(valeurTopic(msg.topics, "corps_sur/etat"));
  if (e === null || typeof e !== "object") {
    return;
  }
  corpsSur.etat = e;
  const [libelle, classe] = CORPS_SUR_ETATS[e.etat] || [String(e.etat), "badge-off"];
  const cause = e.cause ? " — " + (CORPS_SUR_CAUSES[e.cause] || e.cause) : "";
  const badge = $("corps-sur-etat");
  badge.textContent = libelle + cause;
  badge.className = "badge " + classe;
  if (corpsSur.demande === null) {
    $("corps-sur-detail").textContent = texteCorpsSur(e);
  }
  majBoutonRearmer();
}

// Un err du PONT pendant la demande (main perdue…) est le verdict : ne pas laisser croire, 2,5 s
// plus tard, que le nœud a refusé pour sa cause. (Un err n'a pas de topic : attribué à la
// demande en cours, comme pour l'éditeur.)
function surReponseRearmer(msg) {
  if (corpsSur.demande === null || msg.type !== "err") {
    return;
  }
  clearTimeout(corpsSur.demande);
  corpsSur.demande = null;
  $("corps-sur-detail").textContent = "réarmement refusé par le pont : " + msg.reason;
  majBoutonRearmer();
}

// Pourquoi « Réarmer » est inactif (lot S3, 28/11) : un bouton grisé muet laissait croire à une
// panne (séance du 24/11). Fonction PURE (jouée par node dans test_web_protocol.py) : "" = actif.
// Elle ne décide RIEN : la règle reste la ligne `disabled` de majBoutonRearmer, et le pont
// refuse de toute façon sans la main, le nœud sans VERROU ni cause disparue.
function raisonRearmerInactif(ecrivain, etat, demandeEnCours) {
  if (!ecrivain) {
    return "prends la main d'abord pour réarmer";
  }
  if (demandeEnCours) {
    return "";  // la ligne de détail dit déjà « réarmement demandé… »
  }
  if (etat === null) {
    return "rien à réarmer : aucun état reçu du corps sûr";
  }
  if (etat === "VERROU") {
    return "";
  }
  if (etat === "ARME") {
    return "rien à réarmer : le corps sûr est armé";
  }
  if (etat === "DEMARRAGE") {
    return "rien à réarmer : au démarrage, il s'arme seul dès que la cause disparaît";
  }
  return "rien à réarmer : Réarmer ne sert qu'en VERROU";
}

const TITRE_REARMER = "lève un VERROU si sa cause a disparu (lidar sain, pas d'arrêt d'urgence)";

function majBoutonRearmer() {
  const verrou = corpsSur.etat !== null && corpsSur.etat.etat === "VERROU";
  $("corps-sur-rearmer").disabled = !(state.isWriter && verrou && corpsSur.demande === null);
  const raison = raisonRearmerInactif(state.isWriter, corpsSur.etat === null ? null : corpsSur.etat.etat,
                                      corpsSur.demande !== null);
  $("corps-sur-raison").textContent = raison;
  $("corps-sur-rearmer").title = raison ? "inactif : " + raison : TITRE_REARMER;
}

$("corps-sur-rearmer").addEventListener("click", (event) => {
  if (!state.isWriter) {
    return;
  }
  state.attenteAck.corps_sur_rearmer = event.currentTarget;
  state.dernierBouton = event.currentTarget;
  $("corps-sur-detail").textContent = "réarmement demandé…";
  corpsSur.demande = setTimeout(() => {
    corpsSur.demande = null;
    const e = corpsSur.etat || {};
    $("corps-sur-detail").textContent = e.etat === "ARME" ? "réarmé · " + texteCorpsSur(e)
      : "réarmement refusé : cause encore là (" + (CORPS_SUR_CAUSES[e.cause] || e.cause || "?") + ")";
    majBoutonRearmer();
  }, CORPS_SUR_VERDICT_MS);
  majBoutonRearmer();
  envoyer({ type: "corps_sur_rearmer" });
});

// --- Vitesse de la route (SIM-ONLY, visible si hello.rehearsal) ---------------------

function vitesseChoisie() {
  // Arrondi au pas ET borné : la valeur du curseur est une chaîne, et 0.15 peut
  // sortir en 0.15000000000000002 selon le calcul -- on envoie un nombre propre.
  const brute = Number($("scene-vitesse").value);
  return Math.round(clamp(brute, 0, 1) * VITESSE_PAR_UNITE) / VITESSE_PAR_UNITE;
}

// Pendant le glissé : libellé seulement, RIEN n'est envoyé.
$("scene-vitesse").addEventListener("input", () => {
  $("scene-vitesse-val").textContent = Math.round(vitesseChoisie() * 100) + " %";
});

// Au relâchement ("change") : une seule consigne, nombre JSON (0..1).
$("scene-vitesse").addEventListener("change", () => {
  if (!state.isWriter) {
    return;
  }
  envoyerSaisie("route_speed", vitesseChoisie(), $("scene-vitesse"));
});
