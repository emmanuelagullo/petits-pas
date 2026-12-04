(() => {
  const cle = `organisation-rubriques:${location.pathname}`;
  const organisation = document.querySelector('.organisation-rubriques');
  const reperes = window.reperesRubriques;
  const pliable = branche => branche.querySelector(':scope > .outils-organisation > [data-titre-organisation] > details');
  const titre = branche => branche.querySelector(':scope > .outils-organisation > [data-titre-organisation] > :is(.titre-rubrique-statique, details)');

  document.querySelectorAll('[data-renommer-rubrique]').forEach(commande => {
    const panneau = commande.nextElementSibling;
    const branche = commande.closest('[data-rubrique]');
    const formulaire = panneau.querySelector('form');
    const champ = formulaire.elements.nom;
    const menu = panneau.closest('.menu-organisation-rubrique');
    const libelle = titre(branche);
    const annuler = formulaire.querySelector('[data-fermer-renommage]');
    panneau.hidden = true;
    commande.hidden = false;
    annuler.hidden = false;
    commande.addEventListener('click', () => {
      menu.open = false;
      libelle.hidden = true;
      formulaire.classList.add('renommage-rubrique');
      libelle.before(formulaire);
      champ.focus({preventScroll: true});
      champ.select();
    });
    const fermer = () => {
      champ.value = champ.defaultValue;
      champ.dispatchEvent(new Event('input'));
      panneau.append(formulaire);
      formulaire.classList.remove('renommage-rubrique');
      libelle.hidden = false;
      menu.querySelector('summary').focus({preventScroll: true});
    };
    annuler.addEventListener('click', fermer);
    formulaire.addEventListener('keydown', evenement => {
      if (evenement.key !== 'Escape') return;
      evenement.preventDefault();
      fermer();
    });
  });
  const sauvegarde = reperes.lire(cle);
  if (sauvegarde) reperes.restaurer(organisation, sauvegarde.ouvertures || {});

  window.addEventListener('load', () => requestAnimationFrame(() => {
    const branche = document.getElementById(location.hash.slice(1));
    if (sauvegarde) {
      const origine = document.getElementById(sauvegarde.branche);
      const ligne = origine?.getClientRects().length ? origine : document.getElementById(sauvegarde.parent);
      if (ligne) window.scrollBy(0, ligne.getBoundingClientRect().top - sauvegarde.position);
      else window.scrollTo(0, sauvegarde.defilement);
      if (!ligne) return;
      const boutons = [...ligne.querySelectorAll(':scope > .outils-organisation > form button:not([disabled]):not([hidden])')];
      const bouton = boutons.find(b => b.value === sauvegarde.action);
      const libelle = pliable(ligne)?.querySelector('summary') || titre(ligne);
      (bouton || libelle || ligne).focus({preventScroll: true});
    } else if (branche?.matches('[data-rubrique]')) {
      branche.focus({preventScroll: true});
    }
  }), { once: true });

  organisation.addEventListener('submit', evenement => {
    const branche = evenement.target.closest('.branche-organisation');
    const parent = branche?.parentElement.closest('.branche-organisation');
    const action = evenement.submitter?.value || evenement.target.querySelector('input[name=action]')?.value;
    const repere = action === 'rattacher' ? parent : branche;
    if (!reperes.enregistrer(cle, {
      ouvertures: reperes.ouvertures(organisation), branche: repere?.id, parent: parent?.id,
      action, position: (repere || parent)?.getBoundingClientRect().top,
      defilement: window.scrollY,
    })) return;
    const conserver = document.createElement('input');
    conserver.type = 'hidden';
    conserver.name = 'conserver_affichage';
    conserver.value = '1';
    evenement.target.append(conserver);
  });

  let origine, survol;
  const effacerSurvol = () => {
    survol?.removeAttribute('data-depot');
    survol = null;
  };
  document.querySelectorAll('[data-poignee]').forEach(poignee => {
    poignee.hidden = false;
    poignee.addEventListener('dragstart', evenement => {
      origine = poignee.closest('[data-rubrique]');
      evenement.dataTransfer.setData('text/plain', origine.id);
      evenement.dataTransfer.effectAllowed = 'move';
    });
    poignee.addEventListener('dragend', () => {
      origine = null;
      effacerSurvol();
    });
  });
  document.addEventListener('dragover', evenement => {
    const cible = evenement.target.closest('[data-rubrique]');
    if (!origine || !cible || cible === origine || cible.parentElement !== origine.parentElement) {
      if (origine) evenement.dataTransfer.dropEffect = 'none';
      effacerSurvol();
      return;
    }
    evenement.preventDefault();
    evenement.dataTransfer.dropEffect = 'move';
    if (cible !== survol) effacerSurvol();
    survol = cible;
    const boite = (cible.firstElementChild).getBoundingClientRect();
    cible.dataset.depot = evenement.clientY < boite.top + boite.height / 2 ? 'avant' : 'apres';
  });
  document.addEventListener('drop', evenement => {
    const cible = evenement.target.closest('[data-rubrique]');
    if (!origine || !survol || cible !== survol) return;
    evenement.preventDefault();
    const formulaire = origine.querySelector(':scope > .outils-organisation > [data-form-ordre]');
    formulaire.elements.cible_id.value = cible.dataset.rubrique;
    formulaire.elements.apres.value = cible.dataset.depot === 'apres' ? '1' : '';
    effacerSurvol();
    formulaire.requestSubmit(formulaire.querySelector('[value="glisser"]'));
  });
})();
