(() => {
  const contexte = document.querySelector('[data-actualiser-grist]');
  if (!contexte) return;
  const préfixe = 'petits-pas-grist:' + contexte.dataset.actualiserGrist + ':' + contexte.dataset.profil + ':';
  const états = new Map();
  function lire(clé) {
    try {
      return JSON.parse(localStorage.getItem(préfixe + clé)) || états.get(clé) || {};
    } catch {
      return états.get(clé) || {};
    }
  }
  function enregistrer(clé, erreur) {
    const état = lire(clé);
    const date = Date.now();
    état.dernierPassage = date;
    if (erreur) {
      état.dernierÉchec = date;
      état.erreur = erreur;
      état.échecs = (état.échecs || 0) + 1;
    } else {
      état.dernierSuccès = date;
      état.échecs = 0;
    }
    états.set(clé, état);
    try { localStorage.setItem(préfixe + clé, JSON.stringify(état)); } catch {}
    return état;
  }
  function dû(clé, intervalle) {
    const état = lire(clé);
    return Date.now() >= (état.dernierPassage || 0) + intervalle * 2 ** Math.min(état.échecs || 0, 3);
  }
  function afficher(nœud, état) {
    if (!nœud) return;
    const date = valeur => new Date(valeur).toLocaleString('fr-FR', {dateStyle: 'short', timeStyle: 'short'});
    nœud.textContent = [
      état.dernierSuccès && 'Dernier succès · ' + date(état.dernierSuccès),
      état.dernierÉchec && 'Dernier échec · ' + date(état.dernierÉchec) + ' · ' + état.erreur,
    ].filter(Boolean).join(' — ');
    nœud.hidden = !nœud.textContent;
  }
  function planifier(action) {
    function vérifier() {
      if (!document.hidden && navigator.onLine) action();
    }
    addEventListener('online', vérifier);
    document.addEventListener('visibilitychange', vérifier);
    setInterval(vérifier, 30000);
    vérifier();
  }
  window.PetitsPasSynchronisation = {lire, enregistrer, dû, afficher, planifier};
})();
