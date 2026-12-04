window.reperesRubriques = {
  ouvertures(racine) {
    return Object.fromEntries([...racine.querySelectorAll('details[data-rubrique-cle]')]
      .map(rubrique => [rubrique.dataset.rubriqueCle, rubrique.open]));
  },
  restaurer(racine, ouvertures) {
    for (const rubrique of racine.querySelectorAll('details[data-rubrique-cle]')) {
      const cle = rubrique.dataset.rubriqueCle;
      if (Object.hasOwn(ouvertures, cle)) rubrique.open = ouvertures[cle];
    }
  },
  lire(cle) {
    try {
      const etat = JSON.parse(sessionStorage.getItem(cle));
      sessionStorage.removeItem(cle);
      return etat;
    } catch { return null; }
  },
  enregistrer(cle, etat) {
    try {
      sessionStorage.setItem(cle, JSON.stringify(etat));
      return true;
    } catch { return false; }
  },
};
