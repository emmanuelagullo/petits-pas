(() => {
  const afficherBoutons = zone => {
    if (navigator.clipboard) {
      zone.querySelectorAll('[data-copier-lien]').forEach(bouton => { bouton.hidden = false; });
    }
  };
  afficherBoutons(document);
  document.addEventListener('htmx:load', evenement => afficherBoutons(evenement.target));
  document.addEventListener('click', async evenement => {
    const bouton = evenement.target.closest('[data-copier-lien]');
    if (!bouton) return;
    const zone = bouton.closest('[data-lien-catalogue]');
    const champ = zone.querySelector('input');
    const statut = zone.querySelector('[role="status"]');
    try {
      await navigator.clipboard.writeText(champ.value);
      statut.textContent = 'Lien copié.';
    } catch {
      champ.focus();
      champ.select();
      statut.textContent = 'Lien sélectionné. Vous pouvez le copier.';
    }
  });
  const actualisation = document.querySelector('[data-actualiser-grist]');
  const suivi = window.PetitsPasSynchronisation;
  if (!actualisation || !suivi) return;
  const url = actualisation.dataset.actualiserGrist;
  const clé = 'catalogues';
  const intervalle = 30 * 60 * 1000;
  let enCours = false;
  const travauxActifs = new Set();

  function présenter() {
    for (const nœud of document.querySelectorAll('[data-etat-catalogue]')) {
      const référence = 'catalogue:' + nœud.dataset.etatCatalogue;
      if (nœud.hasAttribute('data-resultat-manuel')) {
        suivi.enregistrer(référence, nœud.dataset.erreur);
        nœud.removeAttribute('data-resultat-manuel');
      }
      if (travauxActifs.has(référence)) suivi.activité(nœud);
      else suivi.afficher(nœud, suivi.lire(référence));
      suivi.prochain(nœud, suivi.prochaineÉchéance(référence, clé, intervalle));
    }
  }

  const navigateurLocal = actualisation.dataset.modeLocalNavigateur === 'oui';
  const référence = (classe, catalogue) => 'catalogue:' + classe + ':' + catalogue;

  async function demander(données) {
    const csrf = actualisation.querySelector('[name=csrfmiddlewaretoken]').value;
    const réponse = await fetch(url, {
      method: 'POST', headers: {'X-CSRFToken': csrf, 'Content-Type': 'application/json'},
      body: JSON.stringify(données), signal: AbortSignal.timeout(60000),
    });
    if (!réponse.ok) throw new Error();
    return réponse.json();
  }

  async function vérifierCatalogue(travail, manuelle = false) {
    const identifiant = référence(travail.classe, travail.url);
    travauxActifs.add(identifiant);
    présenter();
    const reponses = {};
    let erreur = 'Petits Pas n’a pas pu vérifier ce catalogue.';
    try {
      for (let étape = 0; étape < 64; étape++) {
        const résultat = await demander({...travail, manuelle, reponses});
        if (!résultat.lecture) {
          erreur = résultat.erreur;
          break;
        }
        const adresse = new URL(résultat.lecture);
        if (adresse.origin !== 'https://grist.numerique.gouv.fr' || adresse.href in reponses) break;
        try {
          const réponse = await fetch(adresse, {credentials: 'omit', redirect: 'error',
            signal: AbortSignal.timeout(15000)});
          if (!réponse.ok) {
            reponses[adresse.href] = {statut: réponse.status};
            continue;
          }
          const corps = await réponse.text();
          if (new TextEncoder().encode(corps).length > 1024 * 1024) {
            reponses[adresse.href] = {erreur: 'taille'};
            continue;
          }
          reponses[adresse.href] = {contenu: JSON.parse(corps)};
        } catch (cause) {
          const erreur = cause.name === 'TimeoutError' ? 'delai' : cause instanceof SyntaxError ? 'format' : 'reseau';
          reponses[adresse.href] = {erreur};
        }
      }
    } catch {}
    travauxActifs.delete(identifiant);
    suivi.enregistrer(identifiant, erreur);
    présenter();
    return erreur;
  }

  async function actualiser() {
    if (enCours || !suivi.dû(clé, intervalle)) return;
    enCours = true;
    try {
      const résultat = await demander({});
      if (navigateurLocal) {
        for (const travail of résultat.travaux) {
          if (suivi.dû(référence(travail.classe, travail.url), intervalle)) await vérifierCatalogue(travail);
        }
      } else {
        for (const {classe, url: catalogue, erreur} of résultat.catalogues) {
          suivi.enregistrer(référence(classe, catalogue), erreur);
        }
      }
      suivi.enregistrer(clé);
      présenter();
    } catch {
      suivi.enregistrer(clé, 'Petits Pas n’a pas pu vérifier les catalogues.');
    } finally {
      enCours = false;
    }
  }

  function sousVerrou(action, attendre = false) {
    if (navigator.locks) {
      return navigator.locks.request('petits-pas-catalogues:' + url, {ifAvailable: !attendre},
        verrou => verrou && action());
    }
    return action();
  }

  if (navigateurLocal) document.addEventListener('submit', async événement => {
    const formulaire = événement.target.closest('[data-actualiser-catalogue-classe]');
    if (!formulaire || événement.submitter?.value !== 'actualiser-catalogue') return;
    événement.preventDefault();
    const bouton = événement.submitter;
    if (bouton.disabled) return;
    bouton.disabled = true;
    const état = formulaire.querySelector('[role=status]');
    état.textContent = 'Actualisation en cours…';
    try {
      const travail = {classe: Number(formulaire.dataset.actualiserCatalogueClasse),
        url: formulaire.elements.namedItem('catalogue').value};
      const erreur = await sousVerrou(() => vérifierCatalogue(travail, true), true);
      if (erreur) état.textContent = erreur;
      else location.reload();
    } catch {
      état.textContent = 'Petits Pas n’a pas pu vérifier ce catalogue.';
    } finally {
      bouton.disabled = false;
    }
  });

  présenter();
  document.addEventListener('htmx:load', présenter);
  suivi.planifier(() => {
    if (suivi.dû(clé, intervalle)) sousVerrou(actualiser)?.catch(() => {});
  }, présenter);
})();
