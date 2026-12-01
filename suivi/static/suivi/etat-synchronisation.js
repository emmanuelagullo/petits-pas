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
  function enregistrer(clé, erreur, partiel = false) {
    const état = lire(clé);
    const date = Date.now();
    état.dernierPassage = date;
    état.partiel = partiel;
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
  function échéance(clé, intervalle) {
    const état = lire(clé);
    return état.dernierPassage
      ? état.dernierPassage + intervalle * 2 ** Math.min(état.échecs || 0, 3) : 0;
  }
  function dû(clé, intervalle) {
    return Date.now() >= échéance(clé, intervalle);
  }
  function prochaineÉchéance(clé, passage, intervalle) {
    const individuelle = échéance(clé, intervalle);
    const commune = échéance(passage, intervalle);
    if (!commune || individuelle <= commune) return Math.max(individuelle, commune);
    const base = Math.max(commune, Date.now());
    return base + Math.max(0, Math.ceil((individuelle - base) / intervalle)) * intervalle;
  }
  const heure = valeur => new Date(valeur).toLocaleTimeString('fr-FR', {hour: '2-digit', minute: '2-digit'});
  const date = valeur => new Date(valeur).toLocaleString('fr-FR', {dateStyle: 'short', timeStyle: 'short'});

  function prochain(nœud, datePrévue) {
    const aide = nœud?.closest('details')?.querySelector('[data-prochain-passage]');
    if (!aide) return;
    aide.hidden = document.hidden;
    aide.textContent = !navigator.onLine ? 'Reprise à la reconnexion'
      : datePrévue <= Date.now() ? 'Prochain passage en attente'
      : 'Prochain passage vers ' + heure(datePrévue);
  }

  function activité(nœud) {
    const pastille = nœud?.closest('details')?.querySelector(':scope > summary [data-etiquette-synchro]');
    if (!pastille) return;
    pastille.textContent = 'En cours';
    pastille.closest('summary').classList.remove('pastille-positive', 'alerte');
  }

  function afficher(nœud, état) {
    if (!nœud) return;
    const pastille = nœud.closest('details').querySelector(':scope > summary [data-etiquette-synchro]');
    if (!état.dernierPassage) return;
    const échec = !!état.échecs;
    const résultat = échec ? état.partiel ? 'Partielle' : 'Échec' : 'À jour';
    if (pastille) {
      pastille.textContent = résultat + ' · ' + heure(état.dernierPassage);
      pastille.closest('summary').classList.toggle('pastille-positive', !échec);
      pastille.closest('summary').classList.toggle('alerte', échec);
    }
    const titre = échec ? état.partiel ? 'Dernière tentative partielle' : 'Dernière tentative échouée'
      : 'Dernière tentative réussie';
    const détail = échec ? état.erreur : '';
    const précédent = échec ? état.dernierSuccès && 'Dernier succès · ' + date(état.dernierSuccès)
      : état.dernierÉchec && 'Échec précédent · ' + date(état.dernierÉchec) + ' · ' + état.erreur;
    nœud.querySelector('[data-derniere-tentative]').textContent = titre + ' · ' + date(état.dernierPassage);
    nœud.querySelector('[data-diagnostic-tentative]').textContent = détail;
    nœud.querySelector('[data-tentative-precedente]').textContent = précédent || '';
    nœud.hidden = false;
  }
  function planifier(action, présenter = () => {}) {
    function vérifier() {
      présenter();
      if (!document.hidden && navigator.onLine) action();
    }
    addEventListener('online', vérifier);
    addEventListener('offline', vérifier);
    addEventListener('storage', présenter);
    document.addEventListener('visibilitychange', vérifier);
    setInterval(vérifier, 30000);
    vérifier();
  }
  window.PetitsPasSynchronisation = {lire, enregistrer, dû, prochaineÉchéance, activité, afficher, prochain, planifier};
})();
