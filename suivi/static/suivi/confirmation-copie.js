(() => {
  const etats = new WeakMap();

  function effacer(statut) {
    clearTimeout(etats.get(statut)?.minuterie);
    etats.delete(statut);
    statut.textContent = '';
  }

  document.addEventListener('toggle', evenement => {
    const panneau = evenement.target;
    if (panneau instanceof HTMLDetailsElement && !panneau.open) {
      panneau.querySelectorAll('[data-statut-copie]').forEach(effacer);
    }
  }, true);

  window.PetitsPasCopie = async (statut, lien, confirmation, secours) => {
    effacer(statut);
    const etat = {};
    etats.set(statut, etat);
    try {
      await navigator.clipboard.writeText(lien);
    } catch {
      if (etats.get(statut) === etat) statut.textContent = secours();
      return;
    }
    if (etats.get(statut) !== etat) return;
    statut.textContent = confirmation;
    etat.minuterie = setTimeout(() => effacer(statut), 4000);
  };
})();
