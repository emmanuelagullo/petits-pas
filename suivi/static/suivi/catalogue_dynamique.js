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
  const reperes = window.reperesRubriques;
  const cleRubriques = `rubriques-catalogue:${location.pathname}`;
  function memoriser(depart, cible = "") {
    const ligne = depart.closest('li[id], [id^="c"][tabindex="-1"]');
    const points = [];
    if (ligne?.id) points.push({id: ligne.id, position: ligne.getBoundingClientRect().top});
    for (let rubrique = depart.closest('[data-rubrique-cle]'); rubrique;
      rubrique = rubrique.parentElement.closest('[data-rubrique-cle]')) {
      const titre = rubrique.querySelector(':scope > summary');
      points.push({rubrique: rubrique.dataset.rubriqueCle, position: titre.getBoundingClientRect().top});
    }
    reperes.enregistrer(cleRubriques, {
      ouvertures: reperes.ouvertures(resultats), points, cible,
      organisation: depart.matches("[data-organiser-rubriques]"),
      creation: depart.matches("[data-ajout-dans-rubrique]")
        || (depart.matches("[data-creation-competence]") && resultats.querySelector("[data-saisie-par-rubriques]") !== null),
      defilement: window.scrollY,
    });
  }
  document.addEventListener('click', evenement => {
    const lien = evenement.target.closest('a[href]');
    if (!lien || (!resultats.contains(lien) && !actions.contains(lien))) return;
    if (evenement.defaultPrevented || evenement.button !== 0 || evenement.ctrlKey || evenement.metaKey || evenement.shiftKey
        || evenement.altKey || lien.download || lien.hasAttribute('download') || lien.target
        || lien.origin !== location.origin || lien.hasAttribute('hx-get')
        || (lien.hash && lien.pathname === location.pathname && lien.search === location.search)) return;
    memoriser(lien, lien.pathname === location.pathname ? lien.hash.slice(1) : "");
  });
  document.addEventListener('submit', evenement => {
    const action = evenement.target;
    if (action.method !== 'post' || !resultats.contains(action) || action.target) return;
    memoriser(action);
  });

  function restaurerRetour({ retourCache = false } = {}) {
    const sauvegarde = reperes.lire(cleRubriques);
    if (retourCache) return;
    if (sauvegarde) reperes.restaurer(resultats, sauvegarde.ouvertures);
    const retour = new URL(location.href);
    const repereCompetence = retour.searchParams.get('repere_competence') === '1';
    if (repereCompetence) {
      retour.searchParams.delete('repere_competence');
      history.replaceState(history.state, '', retour);
    }
    const ancre = document.getElementById(location.hash.slice(1));
    const cibleDemandee = ancre && resultats.contains(ancre) && (sauvegarde?.cible === ancre.id
      || ((repereCompetence || sauvegarde?.creation) && /^c[0-9]+$/.test(ancre.id)));
    if (cibleDemandee) {
      for (let parent = ancre.closest('[data-rubrique-cle]'); parent;
        parent = parent.parentElement.closest('[data-rubrique-cle]')) parent.open = true;
      requestAnimationFrame(() => {
        ancre.scrollIntoView({block: 'nearest'});
        (repereCompetence ? ancre.querySelector("a.entree") || ancre : ancre).focus({preventScroll: true});
      });
      return;
    }
    if (!sauvegarde) return;
    const rubriques = new Map([...resultats.querySelectorAll('[data-rubrique-cle]')]
      .map(rubrique => [rubrique.dataset.rubriqueCle, rubrique]));
    requestAnimationFrame(() => {
      for (const point of sauvegarde.points) {
        const repere = point.id ? document.getElementById(point.id)
          : rubriques.get(point.rubrique)?.querySelector(':scope > summary');
        if (!repere?.getClientRects().length) continue;
        window.scrollBy(0, repere.getBoundingClientRect().top - point.position);
        repere.focus({preventScroll: true});
        return;
      }
      window.scrollTo(0, sauvegarde.defilement);
      const commande = sauvegarde.organisation && resultats.querySelector('[data-organiser-rubriques]');
      (commande || resultats).focus({preventScroll: true});
    });
  }
  window.addEventListener('pageshow', evenement => restaurerRetour({retourCache: evenement.persisted}));
  const retourOrganisation = new URL(location.href);
  if (retourOrganisation.searchParams.has('organisation_terminee')) {
    retourOrganisation.searchParams.delete('organisation_terminee');
    history.replaceState(history.state, '', retourOrganisation);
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
      const memeRecherche = (url.searchParams.get('q') || '') === (new URL(location.href).searchParams.get('q') || '');
      if (memeRecherche || (contenu.content.querySelector('[data-saisie-par-rubriques]')
          && resultats.querySelector('[data-saisie-par-rubriques]'))) {
        reperes.restaurer(contenu.content, reperes.ouvertures(resultats));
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
