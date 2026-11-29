+++
title = "Partager des référentiels entre écoles"
description = "Transmettre un catalogue pédagogique par ZIP et publier des éditions relues."
+++

## Reprendre des compétences depuis un catalogue

Depuis **Compétences → Catalogues et partage**, ouvrez le catalogue et cliquez
sur **Parcourir les compétences**. Lorsqu’une compétence est disponible pour
l’ajout, **Ajouter cette compétence à la classe** l’intègre au référentiel de
la classe. Les nouveautés d’un catalogue se règlent dans la rubrique du
catalogue. L’adoption d’un référentiel de base se fait dans les réglages du
référentiel de la classe.

{{< schema-parcours "catalogue" >}}

## Collaborer dans un espace de partage

Dans **Compétences → Catalogues et partage**, ouvrez **Espace de partage**.
Renseignez le lien du document Grist, cochez **Partager le référentiel de cette
classe dans cet espace**, puis choisissez **Rejoindre l’espace de partage**.
Une autre classe peut rejoindre le même espace. Dans la rubrique de l’espace,
**Synchroniser maintenant** permet de relancer l’échange quand la commande est
proposée. Dépliez l’état de synchronisation pour consulter le résultat.

{{< schema-parcours "partage" >}}

Le document reçoit les rubriques et compétences communes visibles, avec les
textes et illustrations pédagogiques. Les observations, les élèves et leurs
suivis ciblés restent dans Petits Pas. Si le document est public, les personnes
qui obtiennent son lien peuvent y accéder selon les droits configurés dans Grist.
Une classe qui souhaite seulement consulter peut ouvrir le catalogue sans
publier. Lors d’une mise à jour, les modifications locales sont conservées
pour les champs qui divergent. Une variante créée explicitement garde une
identité propre.

## Échanger un fichier ZIP

1. À l’école qui prépare le référentiel, ouvrez **Référentiels de l’école → Exporter un référentiel**. Téléchargez l’édition complète ou une sélection de compétences.
2. Vérifiez les formulations libres et les illustrations avant de transmettre le ZIP. Gardez les formulations génériques et les icônes que l’équipe a le droit de diffuser. Retirez tout nom d’élève, toute photo d’enfant et toute image de production identifiable. Vérifiez la provenance, la licence et les crédits.
3. L’école destinataire ouvre **Importer un référentiel**, examine le fichier puis confirme son ajout au catalogue. Si ses choix annuels sont restreints, elle autorise l’édition pour l’année voulue. Une classe peut ensuite examiner l’adoption ou reprendre quelques compétences.
4. Pour une révision, gardez l’identifiant du référentiel et des compétences existantes. Donnez un nouveau numéro d’édition. L’école destinataire retrouve l’ancienne édition dans l’aperçu des écarts et peut conserver les adaptations de ses classes lors de la mise à jour.

La PWA déjà installée et le programme autonome peuvent recevoir un ZIP sans connexion. Chaque école conserve son propre catalogue et ses propres données.

## Mettre des ZIP relus à disposition

Pour une publication commune, une personne référente peut héberger les ZIP relus sur un site statique et y publier une fiche par référentiel. Indiquez le titre, l’identifiant, l’école ou le collectif auteur, la licence, les crédits des icônes et, pour chaque édition, son numéro, sa date, ses changements et son lien de téléchargement. Gardez une adresse distincte pour chaque édition publiée afin que les destinataires puissent retrouver le fichier exact.

Avant publication, ouvrez le ZIP dans une école fictive et essayez son réimport, puis l’import de la révision si elle existe. Les équipes téléchargent ensuite le fichier et l’importent dans leur installation au moment de leur choix.


Après une publication Grist réussie, **Catalogues et partage** indique la date
sur le catalogue déjà connu. Les autres documents se retrouvent dans
**Destinations de publication**. **Publier de nouveau** ouvre l’export avec la
destination choisie. Pour parcourir les compétences d’une destination, utilisez
**Ajouter aux catalogues de la classe**.

Une **sélection de compétences** exportée en ZIP garde l’identité de chaque
compétence. Elle possède son propre identifiant de référentiel. Petits Pas
l’indique dans la liste des catalogues.


Depuis **Compétences**, utilisez **Sélectionner des compétences à partager**
dans **Préparer un export**, en bas de la liste, puis cochez les compétences. Vous pouvez changer de
filtre ou de référentiel. **Compétences cochées** permet de revoir aussi celles
qui sont hors du filtre courant. **Partager les compétences sélectionnées**
prépare un ZIP et présente les sources avant le téléchargement.


La préparation s’ouvre sous la liste. Les commandes **Cocher les résultats**
agissent dans le filtre courant, y compris dans les rubriques repliées.
**Vider la sélection** efface aussi les choix faits dans d’autres référentiels.

Un export peut combiner plusieurs licences. Petits Pas conserve les indications
de provenance et les conditions de chaque compétence. Si une licence manque, Petits Pas indique le défaut utilisé. Vous pouvez le
modifier dans l’aperçu et télécharger directement la sélection entière.


Depuis **Compétences → […] → Ajouter des compétences depuis un ZIP**,
examinez les ajouts proposés. Petits Pas conserve les compétences déjà
présentes et propose un classement pour les nouvelles. Dépliez
**Voir ou modifier le classement** pour le corriger.
Dans **Catalogues et partage → Référentiels ajoutés par la classe**, le même
formulaire propose de rendre le référentiel disponible séparément. Une nouvelle édition du même référentiel devient celle proposée dans le
catalogue. Les éditions précédentes restent accessibles.


Dans **Compétences**, le ZIP de classe s’examine et se confirme dans la
rubrique ouverte sous l’en-tête. À l’échelle de l’école, **Importer un
référentiel** et **Exporter une édition** s’ouvrent dans **Référentiels de
l’école**. Depuis un catalogue Grist, l’action **Examiner l’édition** prépare
l’import dans les résultats du catalogue.

## Afficher les licences

Ouvrez **[…]** en haut de **Compétences** ou de **Référentiels de l’école**,
puis cochez **Afficher les licences**. Les licences et leurs réglages s’affichent pour la
session. Les avertissements utiles au partage restent visibles dans les deux
modes.

Dépliez **Licence des nouvelles compétences** pour conserver le choix
hérité ou de définir le défaut de la classe ou de l’école. Le défaut de Petits
Pas est CC BY-SA 4.0. Une compétence reprise conserve les conditions de son
origine. Un changement de politique s’applique aux nouvelles créations.
L’administration de l’instance peut fixer son choix avec
`PETITS_PAS_POLITIQUE_LICENCE` dans la configuration du serveur.
