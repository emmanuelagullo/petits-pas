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
  if (cible.id === 'contenu-import-classe') {
    cible.querySelector('input[type="file"]')?.focus({preventScroll: true});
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

document.documentElement.classList.add('verification-zip-automatique');

document.addEventListener('change', evenement => {
  const champ = evenement.target;
  if (!champ.matches('[data-verifier-zip]') || !champ.files.length) return;
  const formulaire = champ.form;
  const etat = formulaire.querySelector('[data-etat-verification-zip]');
  etat.textContent = 'Vérification du ZIP…';
  etat.hidden = false;
  formulaire.requestSubmit();
});

for (const nom of ['htmx:sendError', 'htmx:responseError', 'htmx:timeout']) {
  document.addEventListener(nom, evenement => {
    const formulaire = evenement.target;
    const etat = formulaire.querySelector('[data-etat-verification-zip]');
    if (!etat) return;
    etat.textContent = 'Le ZIP n’a pas pu être vérifié. Réessayez.';
    formulaire.querySelector('[data-verifier-zip-manuellement]').classList.add('verification-zip-reessayer');
  });
}
