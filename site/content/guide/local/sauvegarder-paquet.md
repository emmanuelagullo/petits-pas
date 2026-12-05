+++
title = "Sauvegarder l’école sur cet appareil"
description = "Conserver une copie des données et des photos de l’école."
fiche = true
categorie = "local"
publics = ["direction"]
intentions = ["sauvegarde", "exporter", "ZIP", "photos"]
prerequis = "Vous utilisez Petits Pas dans le navigateur ou le programme installé et vous gérez l’école."
depart = "Gérer l’école → Sauvegardes locales"
statut = "disponible"
+++

## Télécharger et conserver

{{< guide-selon "public" >}}

La commande apparaît dans Petits Pas dans le navigateur et dans le programme installé,
pour un compte de direction. Si vous utilisez le service de votre école, la personne chargée de l’hébergement gère
les sauvegardes : la page **Gérer l’école** n’affiche pas
**Sauvegardes locales**. La [comparaison des interfaces]({{< relref "/guide/local/" >}})
montre cette différence.

{{< /guide-selon >}}

{{< capture-guide src="captures/guide/local/sauvegardes.png" alt="Page Sauvegardes locales d’une école fictive, avec les commandes de téléchargement et de vérification du ZIP" caption="Les sauvegardes locales sont réservées à la direction dans les modes locaux." >}}

Dans **Gérer l’école**, ouvrez **Sauvegardes locales**. Cliquez sur **Télécharger une sauvegarde**. Enregistrez le fichier ZIP dans un emplacement
protégé, hors de l’appareil. Le fichier contient les données de l’école,
ses photos et les éléments nécessaires pour retrouver l’école. Une personne
qui possède ce fichier peut accéder à son contenu.

Vérifiez que le téléchargement est terminé et que le fichier peut être retrouvé
avant de compter sur cette copie. Répétez l’opération selon les besoins de
l’école, notamment avant une mise à jour du programme. Le téléchargement
laisse votre école ouverte sur cet appareil.

{{< guide-selon "navigateur" >}}

Vous pouvez aussi passer par **Outils de l’application → Ouvrir les sauvegardes locales**.

{{< /guide-selon >}}

La page indique la date du dernier ZIP préparé sur cet appareil. Elle propose
de télécharger une nouvelle copie si aucun export n’a été enregistré ou après sept jours.
Cette date ne prouve pas que le fichier a été conservé : gardez une copie hors
de l’appareil, selon l’organisation choisie par l’école.

{{< guide-selon "navigateur" >}}

Dans le navigateur, l’accueil **Les classes** rappelle à la direction de préparer
un premier ZIP dès que l’école contient des données à sauvegarder. Ensuite,
le rappel revient si des données ont changé et si le dernier ZIP date d’au moins
sept jours. **Me le rappeler dans 7 jours** masque ce rappel sur cet appareil.
**Sauvegarder avant la mise à jour** reste accessible pendant ce délai.

{{< /guide-selon >}}

Le ZIP permet aussi un transfert entre programme installé et Petits Pas dans le navigateur,
avec une version compatible. Continuez ensuite les saisies sur une seule copie :
les saisies faites sur une copie ne se reportent pas sur l’autre.

{{< guide-selon "navigateur" >}}

Dans le navigateur, l’[état de récupération]({{< relref "/guide/local/mettre-a-jour-navigateur" >}}#protéger-et-retrouver-les-données) est un autre export. Il peut remonter à l’état conservé avant le dernier remplacement.

{{< /guide-selon >}}

Pour [restaurer une archive]({{< relref "/guide/local/restaurer-paquet.md" >}}), revenez dans la même page.
{{< guide-selon "public" >}}

Les services d’école disposent d’une autre procédure de sauvegarde,
décrite dans la [rubrique Institutions et hébergement]({{< relref "/dsi/" >}}).

{{< /guide-selon >}}
