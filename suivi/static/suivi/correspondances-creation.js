(() => {
  const zone = document.querySelector('[data-correspondances-creation]');
  if (!zone) return;
  const form = zone.closest('form');
  const libelle = form.elements.libelle;
  const enregistrer = form.querySelector('[data-enregistrer]');
  let minuterie, requete;

  function actualiserAction() {
    const distinction = zone.querySelector('details[open] .bouton:not(.discret), input[data-distinction-requise]');
    enregistrer.textContent = distinction ? 'Créer une compétence distincte' : 'Créer la compétence';
    enregistrer.classList.toggle('discret', Boolean(zone.querySelector('details[open] a.bouton:not(.discret)')));
    enregistrer.name = distinction ? 'confirmer_doublon' : 'action';
    enregistrer.value = distinction ? '1' : 'ajouter';
  }

  libelle.addEventListener('input', () => {
    clearTimeout(minuterie);
    requete?.abort();
    zone.replaceChildren();
    actualiserAction();
    minuterie = setTimeout(async () => {
      const url = new URL(location.href);
      url.searchParams.set('correspondances', '1');
      url.searchParams.set('texte', libelle.value);
      requete = new AbortController();
      try {
        const reponse = await fetch(url, {signal: requete.signal});
        if (!reponse.ok || reponse.headers.get('X-Petits-Pas-Correspondances') !== '1') return;
        const html = await reponse.text();
        if (url.searchParams.get('texte') !== libelle.value) return;
        zone.innerHTML = html;
        actualiserAction();
      } catch {
        // La vérification à l’enregistrement reste disponible.
      }
    }, 300);
  });
  actualiserAction();
})();
