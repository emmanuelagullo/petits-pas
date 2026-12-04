/* Le formulaire GET reste disponible lorsque la recherche dynamique échoue. */
(() => {
  const form = document.getElementById('recherche-catalogue');
  if (!form) return;

  const resultats = document.getElementById('catalogue-resultats');
  const etat = document.getElementById('catalogue-etat');
  const {source, domaine, sous_domaine: groupe} = form.elements;
  const soumettre = form.querySelector('.soumission-catalogue button');
  const actions = form.querySelector('[data-actions-catalogue]');
  const filtres = form.querySelector('[data-filtres-actifs]');
  const effacer = form.querySelector('[data-effacer-recherche]');
  const liensSection = form.querySelectorAll("[data-section-competences]");
  const volet = form.querySelector('[data-volet-recherche]');
  if (volet?.dataset.memoireRecherche) {
    const cle = `recherche-competences:${volet.dataset.memoireRecherche}:${volet.dataset.voletRecherche}`;
    try {
      if (!volet.open) volet.open = sessionStorage.getItem(cle) === '1';
    } catch { /* Le dépliable reste utilisable sans stockage de session. */ }
    let ouvert = volet.open;
    volet.addEventListener('toggle', () => {
      if (ouvert === volet.open) return;
      ouvert = volet.open;
      try { sessionStorage.setItem(cle, ouvert ? '1' : '0'); }
      catch { /* Le dépliable reste utilisable sans stockage de session. */ }
    });
  }
  const cleRubriques = `rubriques-avant-organisation:${location.pathname}`;
  resultats.addEventListener('click', evenement => {
    const lien = evenement.target.closest('[data-organiser-rubriques]');
    if (!lien || evenement.button !== 0 || evenement.ctrlKey || evenement.metaKey || evenement.shiftKey || evenement.altKey) return;
    const ouvertures = Array.from(resultats.querySelectorAll('[data-rubrique-cle]'),
      rubrique => [rubrique.dataset.rubriqueCle, rubrique.open]);
    try { sessionStorage.setItem(cleRubriques, JSON.stringify(ouvertures)); }
    catch { /* La navigation reste disponible sans mémoire d’onglet. */ }
  });
  const retourOrganisation = new URL(location.href);
  if (retourOrganisation.searchParams.has('organisation_terminee')) {
    try {
      const ouvertures = new Map(JSON.parse(sessionStorage.getItem(cleRubriques) || '[]'));
      for (const rubrique of resultats.querySelectorAll('[data-rubrique-cle]')) {
        if (ouvertures.has(rubrique.dataset.rubriqueCle)) rubrique.open = ouvertures.get(rubrique.dataset.rubriqueCle);
      }
      sessionStorage.removeItem(cleRubriques);
    } catch { /* À défaut, conserver l’ouverture habituelle des rubriques. */ }
    retourOrganisation.searchParams.delete('organisation_terminee');
    history.replaceState(history.state, '', retourOrganisation);
    resultats.querySelector('[data-organiser-rubriques]')?.focus({preventScroll: true});
  }
  let minuterie, requete, sequence = 0;
  let sectionAMemoriser = false;
  let mutationEnCours;
  let rechercheEnAttente = false;

  function invalider() {
    clearTimeout(minuterie);
    requete?.abort();
    return ++sequence;
  }

  async function actualiser(version) {
    const url = new URL(form.action);
    url.search = new URLSearchParams(new FormData(form));
    const fragment = new URL(url);
    fragment.searchParams.set('fragment', '1');
    if (sectionAMemoriser) fragment.searchParams.set('memoriser_section', '1');
    requete = new AbortController();
    try {
      const reponse = await fetch(fragment, {signal: requete.signal, credentials: 'same-origin'});
      if (!reponse.ok || reponse.headers.get('X-Petits-Pas-Catalogue') !== '1')
        throw new Error('Recherche indisponible');
      const html = await reponse.text();
      if (version !== sequence) return;
      sectionAMemoriser = false;
      const contenu = document.createElement('template');
      contenu.innerHTML = html;
      if (volet) {
        const resume = contenu.content.querySelector('[data-resume-recherche-fragment]');
        volet.querySelector('[data-resume-recherche]').replaceWith(resume.content.cloneNode(true));
      }
      const lienGrille = document.querySelector('[data-grille-classe]');
      const urlGrille = contenu.content.querySelector('[data-url-grille-classe]');
      if (lienGrille && urlGrille) lienGrille.href = urlGrille.dataset.urlGrilleClasse;
      const options = contenu.content.querySelector('[data-options-domaines]').content;
      const groupes = contenu.content.querySelector('[data-options-groupes]').content;
      const compteurs = contenu.content.querySelector('[data-nombre-resultats]').dataset;
      const nombre = Number(compteurs.nombreResultats);
      const propositions = Number(compteurs.nombrePropositions);
      const focusCreation = actions.contains(document.activeElement);
      actions.replaceChildren(contenu.content.querySelector('[data-actions-creation]').content.cloneNode(true));
      filtres.replaceChildren(contenu.content.querySelector('[data-filtres-actifs]').content.cloneNode(true));
      effacer.replaceChildren(contenu.content.querySelector('[data-effacer-recherche]').content.cloneNode(true));
      actions.inert = false;
      domaine.replaceChildren(options.cloneNode(true));
      groupe.replaceChildren(groupes.cloneNode(true));
      url.searchParams.set('domaine', domaine.value);
      url.searchParams.set('sous_domaine', groupe.value);
      if (contenu.content.querySelector('[data-saisie-par-rubriques]') && resultats.querySelector('[data-saisie-par-rubriques]')) {
        const rubriques = new Map(Array.from(resultats.querySelectorAll('[data-rubrique-cle]'),
          rubrique => [rubrique.dataset.rubriqueCle, rubrique.open]));
        for (const rubrique of contenu.content.querySelectorAll('[data-rubrique-cle]')) {
          if (rubriques.has(rubrique.dataset.rubriqueCle)) rubrique.open = rubriques.get(rubrique.dataset.rubriqueCle);
        }
      }
      resultats.replaceChildren(contenu.content);
      window.htmx?.process(resultats);
      resultats.dispatchEvent(new Event("petits-pas:rubriques-actualisees", {bubbles: true}));
      if (focusCreation) (actions.querySelector('[data-creation-competence]') || form.elements.q).focus({preventScroll: true});
      resultats.inert = false;
      for (const lien of liensSection) {
        const section = lien.dataset.sectionCompetences;
        const destination = new URL(url);
        destination.searchParams.set('niveau', section);
        destination.searchParams.set('memoriser_section', '1');
        lien.href = destination;
        if (section === url.searchParams.get('niveau')) lien.setAttribute('aria-current', 'true');
        else lien.removeAttribute('aria-current');
      }
      history.replaceState(history.state, '', url);
      const importer = document.querySelector('[data-importer-zip]');
      if (importer) {
        const destination = new URL(importer.href);
        destination.searchParams.set('retour', url.pathname + url.search);
        importer.href = destination;
        destination.hash = '';
        importer.setAttribute('hx-get', destination.pathname + destination.search);
        window.htmx?.process(importer);
      }
      etat.textContent = propositions
        ? `${propositions} proposition${propositions > 1 ? 's' : ''} dans les autres référentiels`
        : volet && !form.elements.q.value.trim() ? '' : `${nombre} résultat${nombre > 1 ? 's' : ''}`;
    } catch (erreur) {
      if (version === sequence && erreur.name !== 'AbortError') {
        soumettre.hidden = false;
        if (sectionAMemoriser) {
          url.searchParams.set('memoriser_section', '1');
          location.assign(url);
          return;
        }
        actions.inert = false;
        resultats.inert = false;
        etat.textContent = 'Recherche indisponible. Utilisez le bouton Rechercher.';
      }
    } finally {
      if (version === sequence) resultats.removeAttribute('aria-busy');
    }
  }

  function rechercher(evenement) {
    const version = invalider();
    if (source && evenement.target === source) domaine.value = '';
    if ((source && evenement.target === source) || evenement.target === domaine) groupe.value = '';
    actions.inert = true;
    resultats.inert = true;
    resultats.setAttribute('aria-busy', 'true');
    etat.textContent = 'Recherche en cours…';
    if (mutationEnCours) {
      rechercheEnAttente = true;
      return;
    }
    minuterie = setTimeout(() => actualiser(version), evenement.type === 'input' ? 250 : 0);
  }

  resultats.addEventListener('htmx:beforeRequest', evenement => {
    if (evenement.detail.requestConfig.verb !== 'get') mutationEnCours = evenement.detail.xhr;
  });
  document.addEventListener('htmx:afterRequest', evenement => {
    if (!mutationEnCours || evenement.detail.xhr !== mutationEnCours) return;
    mutationEnCours = null;
    if (rechercheEnAttente) {
      rechercheEnAttente = false;
      rechercher({type: 'change', target: form.elements.q});
    }
  });
  document.addEventListener('htmx:afterSwap', evenement => {
    if (evenement.target.matches('[data-lot-zip-applique]'))
      rechercher({type: 'change', target: form.elements.q});
  });
  for (const lien of liensSection) {
    lien.addEventListener('click', evenement => {
      if (evenement.button !== 0 || evenement.ctrlKey || evenement.metaKey || evenement.shiftKey || evenement.altKey) return;
      evenement.preventDefault();
      form.elements.niveau.value = lien.dataset.sectionCompetences;
      sectionAMemoriser = true;
      rechercher(evenement);
    });
  }
  form.elements.q.addEventListener('input', rechercher);
  form.addEventListener('change', evenement => {
    if (evenement.target instanceof HTMLSelectElement || ["inclure_masquees", "inclure_competences_masquees"].includes(evenement.target.name)) rechercher(evenement);
  });
  form.addEventListener('submit', evenement => {
    if (soumettre.hidden) {
      evenement.preventDefault();
      rechercher(evenement);
    }
  });
  soumettre.hidden = true;
})();
