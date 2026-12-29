"use strict";
/*
 * Démarrage de la page scène : chargé EN DERNIER, il appelle les install* de tous les
 * fichiers scene_*.js, puis ouvre la connexion.
 * Découpé de scene.js (L5-7c, D11) ; carte des fichiers et ordre de chargement en tête de scene.js.
 */

// --- Erreurs récentes dans le bandeau (spec refonte, D8) -----------------------
// logErreur (commun.js, partagé avec la régie) remplit #journal-erreurs ; on ne
// touche pas commun.js : un observateur tient le compteur à jour.
function installerErreurs() {
  const liste = $("journal-erreurs");
  const majCompteur = () => {
    const nb = liste.children.length;
    $("scene-erreurs-nb").textContent = String(nb);
    $("scene-erreurs").hidden = nb === 0;
    if (nb === 0) {
      $("scene-erreurs").open = false;
    }
  };
  new MutationObserver(majCompteur).observe(liste, { childList: true });
  $("scene-erreurs-vider").addEventListener("click", () => liste.replaceChildren());
  majCompteur();
}

// --- Démarrage ------------------------------------------------------------------------

construirePersonas();
installerErreurs();
installerVues();
installerOnglets();
installerEditeur();
installerCoulisses();
installerAudio();
installerPartenaire();
installerRaccourcis();
// Tout est inerte et la répétition masquée jusqu'au premier hello du serveur.
installerPerception();
installerExterieur();
liaison.surLiaison();
installerVideo();
installerVisage();
installerBugs();
requestAnimationFrame(peindreLumieres);
connecter();
