document.addEventListener('htmx:beforeRequest', evenement => {
  const id = evenement.detail.elt.dataset.ouvrirRubrique;
  if (!id) return;
  const rubrique = document.getElementById(id);
  if (!rubrique) return;
  rubrique.hidden = false;
  rubrique.open = true;
});
document.addEventListener('htmx:afterSwap', evenement => {
  const cible = evenement.target;
  const origine = evenement.detail.requestConfig?.elt;
  if (cible.id === 'contenu-import-classe' || origine?.matches('[data-ouvrir-zip-catalogue]')) {
    cible.querySelector('input[type="file"]')?.focus({preventScroll: true});
  } else if (origine?.matches('[data-annuler-zip-catalogue]')) {
    cible.querySelector('[data-ouvrir-zip-catalogue]')?.focus({preventScroll: true});
  }
});

document.addEventListener('click', evenement => {
  const annuler = evenement.target.closest('[data-replier-import]');
  const rubrique = annuler?.closest('#import-referentiel');
  if (!rubrique) return;
  evenement.preventDefault();
  rubrique.open = false;
  rubrique.hidden = true;
  document.getElementById('contenu-import-classe').replaceChildren();
  document.querySelector('[data-importer-zip]')?.focus({preventScroll: true});
});

document.addEventListener('htmx:afterSwap', evenement => {
  const bilan = document.getElementById('bilan-import-classe');
  const resultat = evenement.target.matches('[data-lot-zip-applique]') ? evenement.target : null;
  if (!bilan || !resultat) return;
  const rubrique = resultat.closest('#import-referentiel');
  if (!rubrique) return;
  bilan.replaceChildren(resultat.querySelector('[role="status"]'));
  rubrique.open = false;
  rubrique.hidden = true;
  document.querySelector('[data-importer-zip]')?.focus({preventScroll: true});
});
