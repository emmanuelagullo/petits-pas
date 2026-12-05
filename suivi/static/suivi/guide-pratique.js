(() => {
  const guide = document.querySelector('[data-guide-integre]');
  if (!guide) {
    document.addEventListener('click', event => {
      const lien = event.target.closest('[data-entree-guide]');
      if (!lien || event.defaultPrevented) return;
      const origine = new URL(location.href);
      const catalogue = document.querySelector('#decouvrir-referentiels details[data-panneau-principal][open]');
      if (catalogue?.id) {
        origine.searchParams.set('catalogue', catalogue.id);
        origine.hash ||= 'carte-' + catalogue.id;
      }
      const entree = new URL(lien.href);
      entree.searchParams.set('retour', origine.pathname + origine.search + origine.hash);
      lien.href = entree.href;
    });
    return;
  }

  const accueil = new URL(guide.dataset.guideIntegre, location.href);
  const dossier = new URL('../', accueil);
  const page = new URL(location.href);
  const recherche = guide.querySelector('[data-recherche-guide]');
  const zone = guide.querySelector('[data-contenu-guide]');
  const titre = guide.querySelector('#titre-guide');

  function adresseInterne(url) {
    return url.origin === dossier.origin && url.pathname.startsWith(dossier.pathname);
  }

  function lienGuide(fiche) {
    const lien = new URL(page);
    lien.hash = fiche.hash;
    lien.searchParams.delete('fiche');
    if (cheminGuide(fiche) !== cheminGuide(accueil)) {
      lien.searchParams.set('fiche', fiche.pathname.slice(dossier.pathname.length));
    }
    return lien;
  }

  const profil = new Set(guide.dataset.guideProfil.split(' '));

  function correspond(condition) {
    return condition.split(' ').every(nom => nom.startsWith('!')
      ? !profil.has(nom.slice(1)) : profil.has(nom));
  }

  function cheminGuide(url) {
    return decodeURIComponent(url.pathname.slice(dossier.pathname.length)).replace(/(?:^|\/)index\.html$/, '/');
  }

  function ficheGuide(url) {
    return adresseInterne(url) && /(?:\/|\.html)$/.test(url.pathname);
  }

  function afficherRecherche() {
    recherche.querySelector('a').href = lienGuide(accueil).href;
    recherche.hidden = false;
  }

  async function ouvrir() {
    const fiche = new URL(page.searchParams.get('fiche') || accueil.pathname, dossier);
    if (!ficheGuide(fiche)) throw new Error();
    const manifeste = await fetch(new URL('guide-conditions.json', dossier), {redirect: 'error'});
    if (!manifeste.ok) throw new Error();
    const {fiches, variantes} = await manifeste.json();
    const disponible = url => {
      const cible = cheminGuide(url);
      return Object.entries(fiches).every(([chemin, condition]) =>
        !cible.startsWith(chemin) || correspond(condition));
    };
    const variante = url => Object.entries(variantes[cheminGuide(url)] || {})
      .find(([condition]) => correspond(condition))?.[1];

    if (!disponible(fiche)) {
      zone.replaceChildren();
      afficherRecherche();
      guide.querySelector('[data-guide-inapplicable]').hidden = false;
      return;
    }
    const réponse = await fetch(fiche, {redirect: 'error'});
    if (!réponse.ok) throw new Error();
    const doc = new DOMParser().parseFromString(await réponse.text(), 'text/html');
    const contenu = doc.querySelector('main article.prose') || doc.querySelector('main#contenu');
    const heading = contenu?.querySelector('h1');
    if (!heading) throw new Error();

    const surAccueil = cheminGuide(fiche) === cheminGuide(accueil);
    titre.textContent = surAccueil ? 'Guide pratique de votre Petits Pas'
      : variante(fiche)?.titre || heading.textContent;
    document.title = titre.textContent + ' · Petits Pas';
    heading.remove();
    contenu.querySelectorAll('script').forEach(script => script.remove());
    contenu.querySelectorAll('[data-guide-selon]').forEach(bloc => {
      if (!correspond(bloc.dataset.guideSelon)) bloc.remove();
    });
    for (const ancre of contenu.querySelectorAll('a[href]')) {
      if (!contenu.contains(ancre) || ancre.getAttribute('href').startsWith('#')) continue;
      const url = new URL(ancre.getAttribute('href'), fiche);
      if (!ficheGuide(url)) continue;
      const carte = ancre.closest('[data-guide-entry]');
      if (!disponible(url)) {
        const ligne = ancre.closest('li');
        if (carte) carte.remove();
        else if (ligne?.textContent.trim() === ancre.textContent.trim()) ligne.remove();
        else ancre.replaceWith(...ancre.childNodes);
      } else {
        const adaptation = variante(url);
        if (!adaptation || !carte) continue;
        ancre.textContent = adaptation.titre;
        carte.querySelector('h2 + p').textContent = adaptation.description;
        carte.dataset.guideText = adaptation.recherche;
      }
    }
    for (const élément of contenu.querySelectorAll('[href], [src]')) {
      for (const attribut of ['href', 'src']) {
        const valeur = élément.getAttribute(attribut);
        if (!valeur || valeur.startsWith('#')) continue;
        const url = new URL(valeur, fiche);
        const pageGuide = url.pathname.endsWith('/') || url.pathname.endsWith('.html');
        élément.setAttribute(attribut, attribut === 'href' && adresseInterne(url) && pageGuide
          ? lienGuide(url).href : url.href);
      }
    }
    if (surAccueil) {
      const champRecherche = contenu.querySelector('[data-guide-search]');
      if (champRecherche) contenu.prepend(champRecherche);
    } else {
      afficherRecherche();
    }
    zone.replaceChildren(...contenu.childNodes);
    const champ = zone.querySelector('[data-guide-query]');
    if (champ) {
      champ.value = page.searchParams.get('q') || '';
      if (!page.hash && document.activeElement === document.body) champ.focus();
      champ.addEventListener('input', () => {
        if (champ.value) page.searchParams.set('q', champ.value);
        else page.searchParams.delete('q');
        history.replaceState(history.state, '', page);
      });
      const script = document.createElement('script');
      script.src = new URL('js/guide.js', dossier).href;
      script.addEventListener('load', () => champ.dispatchEvent(new Event('input')), {once: true});
      document.head.append(script);
      zone.addEventListener('click', event => {
        const ancre = event.target.closest('a[href]');
        if (!ancre) return;
        const url = new URL(ancre.href);
        if (url.origin !== page.origin || url.pathname !== page.pathname) return;
        if (champ.value) url.searchParams.set('q', champ.value);
        else url.searchParams.delete('q');
        ancre.href = url.href;
      });
    }
    if (page.hash) document.getElementById(decodeURIComponent(page.hash.slice(1)))?.scrollIntoView();
  }

  ouvrir().catch(() => {
    zone.replaceChildren();
    if (page.searchParams.has('fiche')) afficherRecherche();
    guide.querySelector('[data-guide-indisponible]').hidden = false;
  });
})();
