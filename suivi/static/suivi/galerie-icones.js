for (const galerie of document.querySelectorAll('[data-galerie-images]')) {
  const formulaire = galerie.closest('form');
  const icone = formulaire.elements.icone;
  const apercu = formulaire.querySelector('[data-apercu-icone]');
  const boutons = Array.from(galerie.querySelectorAll('[data-choisir-image]'));
  function actualiser() {
    const selection = boutons.find(bouton => bouton.dataset.choisirImage === icone.value);
    for (const bouton of boutons) {
      bouton.disabled = icone.disabled;
      bouton.setAttribute('aria-pressed', String(bouton === selection));
    }
    apercu.hidden = icone.disabled || !selection;
    if (!apercu.hidden) {
      const image = apercu.querySelector('img');
      image.src = selection.querySelector('img').src;
      image.alt = icone.selectedOptions[0].textContent;
    }
  }
  for (const bouton of boutons) {
    bouton.addEventListener('click', () => {
      icone.value = bouton.dataset.choisirImage;
      icone.dispatchEvent(new Event('change', { bubbles: true }));
    });
  }
  formulaire.addEventListener('change', actualiser);
  formulaire.addEventListener('reset', () => setTimeout(actualiser));
  galerie.hidden = false;
  actualiser();
}
