+++
title = "Partager des référentiels avec Grist"
description = "Rejoindre un espace de partage, suivre un catalogue ou créer un espace d’échange pour l’équipe."
type = "guide"
fiche = true
categorie = "eleves-classes"
publics = ["responsable", "direction"]
intentions = ["Grist", "invitation", "lien", "partage", "collaborer", "catalogue"]
prerequis = "Vous gérez une classe. Pour collaborer, utilisez un espace de partage accessible en écriture."
depart = "Compétences → Catalogues et partage"
statut = "disponible"
+++

Pour un échange régulier, utilisez un espace de partage Grist. Il peut réunir
des collègues d’une même école, même si chacun utilise Petits Pas sur son propre
appareil, ou des collègues de plusieurs écoles. Pour un envoi ponctuel,
[échangez un fichier ZIP]({{< relref "/referentiels/partage-zip" >}}).

## Utiliser un lien reçu {#utiliser-un-lien-recu}

Si vous avez reçu une invitation, l’espace ou le catalogue existe déjà.
Ouvrez le lien là où vous utilisez habituellement Petits Pas et connectez-vous
si l’application vous le demande.

- **Invitation à collaborer.** Choisissez votre classe si plusieurs sont
  proposées. Dans **Rejoindre un espace de partage**, vérifiez que
  **Partager le référentiel de cette classe dans cet espace** est coché et
  confirmez. Votre classe partage son référentiel et peut parcourir ceux
  des collègues.
- **Invitation à suivre un catalogue.** Confirmez l’ajout au catalogue
  proposé. Vous pourrez parcourir les compétences et en ajouter au suivi
  de la classe. Votre référentiel reste dans Petits Pas.
- **Adresse du document Grist.** Depuis **Compétences → Catalogues et
  partage**, ouvrez **Rejoindre un espace de partage** pour contribuer,
  ou **Ajouter un catalogue Grist** pour le consulter. Collez l’adresse dans le
  formulaire correspondant.

{{< capture-guide src="captures/referentiels/partage-espace.png" compacte=true alt="Rubrique Rejoindre un espace de partage dans la classe fictive des Coccinelles" caption="Dans Les Coccinelles, Rémi peut relier sa classe à un espace et choisir de partager son référentiel." >}}

### Vérifier le partage et parcourir les compétences {#verifier-le-partage}

Dans **Catalogues et partage**, ouvrez la rubrique de l’espace. Dépliez
l’état de synchronisation pour lire le résultat de la dernière tentative.
**Synchroniser maintenant** permet de vérifier tout de suite si de nouvelles
compétences sont disponibles. Pour un premier essai à deux, chaque classe
peut créer une compétence fictive différente, puis synchroniser. Après
l’envoi des deux classes, relancez la synchronisation des deux côtés et
cherchez la compétence de l’autre classe.

Ouvrez son référentiel puis **Parcourir les compétences**. Une compétence
reçue reste disponible à l’ajout. Avec **Ajouter cette compétence à la
classe**, vous l’intégrez au suivi. Si une mise à jour diverge d’une
adaptation de votre classe, Petits Pas garde l’adaptation locale. Pour
changer de référentiel de base, passez par les réglages du référentiel.

{{< capture-guide src="captures/presentation/sources.png" alt="Choix du référentiel à parcourir dans la page Compétences" caption="Après avoir ouvert un référentiel reçu, Rémi retrouve ses compétences dans la liste." >}}

Pour retrouver les référentiels reçus, choisir dans lesquels piocher ou
régler les nouveautés, voir [Parcourir les catalogues de la classe]({{< relref "/guide/eleves-classes/parcourir-catalogues" >}}).

## Créer un espace d’échange dans Grist {#creer-un-espace-grist}

Cette étape concerne l’équipe qui souhaite ouvrir un espace et n’a encore
aucun lien pour le rejoindre. Une seule personne prépare le document,
puis invite les collègues.

1. Connectez-vous à [Grist de l’État](https://grist.numerique.gouv.fr/).
   Cliquez sur **Ajouter nouveau → Créer un document vide**, puis donnez-lui
   un nom, par exemple **École des Tilleuls — Espace d’échange**. Voir
   [Créer un document dans Grist](https://support.getgrist.com/fr/creating-doc/).
2. Dans le document, ouvrez le menu **Partager** en haut à droite, puis
   **Gérer les utilisateurs**. Activez **Accès public**, choisissez le rôle
   **Éditeur**, puis confirmez. Copiez le lien du document. Voir les
   [écrans de partage de Grist](https://support.getgrist.com/fr/sharing/).
3. Dans Petits Pas, utilisez **Compétences → Catalogues et partage →
   Rejoindre un espace de partage**. Collez l’adresse, cochez **Partager le
   référentiel de cette classe dans cet espace** et confirmez. Petits Pas
   prépare le document pour l’échange.
4. Dans les réglages de l’espace, utilisez **Inviter à collaborer** pour
   les collègues qui contribuent, et **Faire suivre le catalogue** pour
   les collègues qui souhaitent y piocher. Transmettez les liens par un
   canal privé.

Le rôle **Éditeur** permet à Petits Pas de lire et d’écrire sans demander
de connexion à Grist à chaque collègue. Toute personne qui obtient
l’adresse du document peut le modifier. Les deux invitations orientent
vers des usages différents dans Petits Pas. Les droits du document restent
ceux réglés dans Grist.

Utilisez un document réservé aux compétences, rubriques, formulations
génériques et illustrations pédagogiques que vous pouvez partager. Les
élèves, leurs observations et leurs traces restent dans Petits Pas.

## Publier une édition dans Grist

Depuis **Compétences → Préparer un export**, une classe peut publier le
référentiel de la classe ou une sélection de compétences. Après une
publication, **Catalogues et partage** indique la date sur le catalogue
déjà connu. Les autres documents figurent dans **Destinations de
publication**. **Publier de nouveau** rouvre la destination choisie.
**Ajouter aux catalogues de la classe** permet de parcourir ses compétences.
Le destinataire peut utiliser **Examiner l’édition** dans le catalogue
pour préparer son import.

## Afficher les licences {#afficher-les-licences}

Ouvrez **[…]** en haut de **Compétences** ou de **Référentiels de l’école**,
puis cochez **Afficher les licences**. Les licences et leurs réglages s’affichent pour la
session. Les avertissements utiles au partage restent visibles dans les deux
modes.

Dépliez **Licence des nouvelles compétences** pour conserver le choix
de l’école ou définir une autre licence pour la classe. Le défaut de Petits
Pas est CC BY-SA 4.0. Une compétence reprise conserve les conditions de son
origine. Un changement de politique s’applique aux nouvelles créations.
