+++
title = "Inventaire des tâches"
description = "Fonctions accessibles, publics concernés et limites actuelles de l’interface."
+++

Cet inventaire est établi à partir des vues, formulaires, autorisations, tests
et scénarios de démonstration. Les fiches précisent les différences entre modes
et les limites des versions publiées.

Les statuts employés sont :

- **disponible** : le parcours peut être accompli dans l’interface ;
- **interne** : la règle ou le service existe, sans parcours utilisateur ;
- **absent** : aucune fonction correspondante n’est actuellement proposée.

## Accéder à Petits Pas

| Je voudrais… | Pour qui ? | État | Point important |
| --- | --- | --- | --- |
| Me connecter et revenir à la page demandée | Toute personne autorisée | Disponible | Le compte doit posséder une responsabilité ou une affectation active. |
| Créer mon compte depuis une invitation | Personne invitée | Disponible | Mot de passe d’au moins douze caractères (huit sur l’appareil local), ni trop courant ni composé de chiffres seuls. Une fonction peut avoir été préparée par la direction. |
| Rattacher mon compte existant à une école | Personne invitée | Disponible | L’adresse du compte doit correspondre à l’invitation. |
| Retrouver l’accès avec ma clé de secours | Toute personne ayant un compte sur l’appareil local | Disponible | Sans courriel ; nouveau mot de passe d’au moins huit caractères, connexion immédiate et nouvelle clé remise. Voir la [fiche]({{< relref "/guide/local/retrouver-acces/" >}}). |
| Retrouver l’accès sans clé (dernier recours) | Toute personne ayant un compte sur l’appareil local | Selon le choix de l’école | Autorisé par défaut à l’installation, modifiable par la direction ; consigné au journal ; sessions du compte fermées. |
| Autoriser ou interdire le dernier recours | Direction | Disponible | Gérer l’école → Accès sur cet appareil ; l’interdire exige de recopier sa clé de secours. |
| Faire le choix du dernier recours après une mise à jour | Direction (appareil local) | Disponible | Écran proposé à l’accueil tant que le choix n’est pas fait ; « Plus tard » le masque jusqu’à la connexion suivante ; remet la clé de secours. |
| Obtenir un lien de réinitialisation pour un collègue | Direction (appareil local) | Disponible | Équipe pédagogique ; lien affiché une seule fois, à remettre en main propre ; consigné au journal. |
| Réinitialiser mon mot de passe | Toute personne disposant d’un compte | Selon l’installation | Nécessite l’envoi de courriel ; la réponse ne révèle pas si l’adresse est connue ; les sessions ouvertes sont fermées. |
| Changer mon mot de passe quand je suis connecté | Toute personne autorisée | Disponible | Depuis Mon compte ; mot de passe actuel exigé ; les sessions ouvertes sur d’autres appareils sont fermées. Voir la [fiche]({{< relref "/guide/equipe/changer-mot-de-passe/" >}}). |
| Ajouter un code de vérification à mon mot de passe (second facteur) | Toute personne autorisée | Selon l’installation | Nécessite que l’hébergeur ait activé la fonction ; code à six chiffres produit par une application (téléphone, tablette), un jeton ou un logiciel du poste. Voir la [fiche]({{< relref "/guide/equipe/second-facteur/" >}}). |
| Me connecter avec un code de secours | Personne ayant configuré le second facteur | Selon l’installation | Dix codes à usage unique, remis une seule fois à la configuration ; régénérables. |
| Réutiliser un lien accepté, révoqué ou expiré | — | Refusé | Une nouvelle invitation doit être créée. |
| Réessayer sans limite un mot de passe erroné | — | Refusé | Blocage temporaire de l’identifiant depuis l’adresse concernée, après plusieurs essais manqués. |
| Choisir entre plusieurs écoles | Personne rattachée à plusieurs écoles | Absent | Le contexte d’école est actuellement choisi automatiquement. |

## Observer les apprentissages

| Je voudrais… | Responsable | Associé | Contributeur | Direction seule |
| --- | ---: | ---: | ---: | ---: |
| Voir les élèves d’une classe | Oui | Oui | Vue minimale | Vue administrative |
| Consulter le suivi complet d’un élève | Oui | Oui | Non | Non |
| Filtrer le suivi par niveau ou sur tout le cycle | Oui | Oui | Non | Non |
| Créer une compétence et une réussite pour les élèves sélectionnés | Oui | Non | Non | Non |
| Ajouter des élèves au suivi libre sans réussite | Oui | Non | Non | Non |
| Modifier l’état d’une acquisition | Oui | Non | Non | Non |
| Choisir une compétence pour toute la classe | Oui | Oui | Non | Non |
| Consulter une grille de suivi | Oui | Oui | Non | Non |
| Télécharger la grille en PDF | Oui | Non | Non | Non |

## Ajouter et gérer des traces

| Je voudrais… | État | Limite importante |
| --- | --- | --- |
| Ajouter un commentaire ou une photographie | Disponible | Une affectation active autorisant la contribution est nécessaire. |
| Ajouter une trace commune pour plusieurs élèves | Responsable seulement | Même classe et même année ; sélection explicite des élèves. |
| Personnaliser une trace commune pour un élève | Disponible selon le rôle | La version personnelle évolue indépendamment ; la photo est initialement réutilisée. |
| Utiliser une formulation proposée | Disponible | Choix dans un menu, insertion au curseur ; le commentaire reste libre. |
| Modifier ma propre trace | Disponible | Seulement pendant une affectation active dans la classe. |
| Modifier une trace d’une autre personne | Responsable seulement | L’auteur et le dernier éditeur restent distingués. |
| Masquer ou réafficher une trace dans le carnet | Disponible selon le rôle | Le contenu reste conservé. |
| Retirer une trace | Disponible | La trace quitte le suivi courant, mais reste conservée dans l’historique. |
| Restaurer une trace retirée | Responsable seulement | Seulement dans la scolarité courante. |
| Voir une photographie | Disponible selon le périmètre | Les médias restent privés et contrôlés par le serveur. |
| Télécharger l’original d’une photographie | Responsable ou auteur autorisé | Le téléchargement significatif est audité. |

## Bilans et carnets

| Je voudrais… | État | Public ou limite |
| --- | --- | --- |
| Ajouter quelques mots sur le parcours | Disponible | Responsable de la classe. |
| Modifier, masquer ou retirer un bilan | Disponible | Responsable ; un seul bilan par date et scolarité. |
| Prévisualiser un carnet | Disponible | Responsable ou enseignant associé. |
| Choisir réussites, observations ou référentiel complet | Disponible | Options de prévisualisation et de génération. |
| Regrouper par année, mois ou bilan | Disponible | Le regroupement « aucun » est également proposé. |
| Utiliser une ou deux colonnes | Disponible | Valeur habituelle définissable par la direction. |
| Afficher attendus, sous-domaines et bilans | Disponible | Chaque option peut être activée séparément. |
| Télécharger le PDF individuel | Disponible | Responsable seulement. |
| Générer les carnets d’une classe | Disponible | Responsable. Un PDF par élève dans un ZIP sur le service ou le programme, un document groupé ou un carnet à la fois. |
| Préparer des cartes à découper | Disponible | Responsable. À partir des traces visibles ou des compétences retenues, avec planches par élève ou partagées. |
| Définir les paramètres habituels des carnets | Disponible | Direction. |
| Choisir les images proposées et la photo de couverture | Disponible | Direction pour l’école, responsable pour la classe ; hériter, remplacer, désactiver et choisir si l’image accompagne aussi les photos. Toutes les photos des traces affichées restent présentes. |
| Adapter les formulations proposées | Disponible | Par proposition, à l’école ou dans la classe ; les traces enregistrées gardent leur texte. |

## Classes et élèves

| Je voudrais… | État | Public ou limite |
| --- | --- | --- |
| Créer une classe pour une année scolaire | Disponible | Direction ; la classe commence « en préparation ». |
| Attribuer un responsable puis activer la classe | Disponible | Direction ; activation impossible sans responsable actif. |
| [Renommer une classe]({{< relref "/guide/eleves-classes/ajouter-eleves" >}}) | Disponible | Responsable de la classe ou direction, depuis le titre dans Gérer les élèves. |
| Archiver ou supprimer une classe | Absent | Le modèle prévoit un état archivé, sans parcours d’interface. |
| Coller une liste de nouveaux élèves | Disponible | Responsable ou direction selon le périmètre. |
| Ajouter un élève déjà connu | Disponible | Direction. |
| Modifier le niveau d’un élève | Disponible | Responsable de la classe ou direction selon le contexte. |
| Corriger le prénom, le nom ou l’année de naissance | Disponible | Responsable autorisé ou direction. |
| Déplacer un élève dans une autre classe | Disponible | Direction et confirmation explicite. |
| Retirer un élève de la classe | Disponible sous condition | Refus si des traces ou bilans sont rattachés à cette scolarité. |
| Archiver sans supprimer le parcours | Disponible | Depuis la composition ou, pour la direction, depuis le parcours scolaire. Les scolarités sont conservées. |
| Réactiver un élève archivé | Disponible | Une nouvelle scolarité peut ensuite être nécessaire. |
| Préparer une nouvelle année scolaire | Disponible | Direction ; les années précédentes sont conservées. |
| Rechercher les élèves par année, niveau ou état | Disponible | Annuaire réservé à la direction. |
| Valider un rapprochement avec un dossier existant | Disponible | La direction décide ; aucune fusion automatique des homonymes. |

## Équipe et gouvernance

| Je voudrais… | État | Public ou limite |
| --- | --- | --- |
| Voir les membres et leurs coordonnées | Disponible | Direction. |
| Voir les collaborateurs d’une classe | Disponible | Personnes affectées ; coordonnées non affichées. Une invitation en cours y figure sans adresse, sauf pour la direction. |
| Inviter une nouvelle personne | Disponible | Direction ; courriel automatique si configuré, sinon lien à transmettre manuellement, affiché une seule fois. |
| Préparer une fonction dès l’invitation | Disponible | Direction ; conservée à l’acceptation (accès selon ses dates et l’activation de la classe), annulable avant ; choix possible seulement à la création de l’invitation. |
| Révoquer une invitation encore valable | Disponible | Direction ; les fonctions préparées sont annulées avec elle, comme à l’expiration. |
| Attribuer une fonction de classe | Disponible | Responsable, enseignant associé ou contributeur. |
| Limiter une affectation dans le temps | Disponible | Date de fin facultative et motif conservé. |
| Remplacer le responsable d’une classe | Disponible | Création et retrait sont réalisés dans une même transaction. |
| Terminer une affectation | Disponible | Le dernier responsable doit d’abord être remplacé. |
| Suspendre une affectation en urgence | Disponible | Motif obligatoire ; une anomalie peut être ouverte. |
| Choisir pour quelles fonctions le second facteur est exigé ou retiré | Selon l’installation | Direction, dans le cadre fixé par l’hébergeur. Voir la [fiche]({{< relref "/guide/equipe/second-facteur-ecole/" >}}). |
| Réinitialiser le second facteur d’une personne qui a perdu son générateur de codes | Selon l’installation | Direction, pour les personnes n’exerçant pas la direction ; les autres relèvent de l’hébergeur. |
| Accorder ou retirer les droits de gestion de l’école | Disponible | Plusieurs comptes personnels ; mot de passe et continuité contrôlés. Voir la [fiche]({{< relref "/guide/equipe/gerer-droits-ecole/" >}}). |

## Utiliser Petits Pas sur cet appareil

| Je voudrais… | État | Point important |
| --- | --- | --- |
| Télécharger l'installateur Windows, le programme Mac (essai) ou le programme Linux | Selon publication | Consulter la fiche de téléchargement pour les versions et fichiers effectivement publiés. |
| Installer ou mettre à jour le programme | Disponible | Le setup Windows guide l'installation et la mise à jour ; les données restent séparées du programme. |
| Revenir à la version précédente du programme | Technique uniquement sous Windows | Pas de bouton dans le setup ; une migration de la base peut empêcher une ancienne version de relire l'école. |
| Télécharger un ZIP du paquet local | Disponible en mode local | Direction ; conserve la base, les médias et la clé du paquet. |
| Exporter une école du service vers un ZIP local | Selon version et installation | Direction active et autorisation explicite du service ; toutes les classes et années conservées. Voir la [fiche]({{< relref "/guide/service/exporter-ecole/" >}}). |
| Exporter une copie indépendante d’une classe | Selon version et installation | Responsable actif ; local ou autorisation serveur distincte. Une classe/année ; aucune fusion. Voir la [fiche]({{< relref "/guide/eleves-classes/exporter-classe/" >}}). |
| Transférer un ZIP local vers une nouvelle école du service | Exploitant uniquement, selon version | Vérification et confirmation par commande ; direction explicite, droits à recréer. Aucun remplacement ni fusion. Voir le [parcours]({{< relref "/guide/service/importer-zip/" >}}). |
| Restaurer un ZIP du paquet local | Disponible en mode local | Direction ; après vérification et confirmation, l’application redémarre et l’ancien paquet reste dans un dossier séparé. |

Plusieurs personnes peuvent se relayer avec leurs comptes sur cet appareil.
Il n’y a pas de synchronisation entre appareils. Les [fiches du mode local]({{< relref "/guide/local/" >}})
décrivent les manipulations. Le déploiement serveur garde ses propres procédures
de sauvegarde et de reprise.

## Fonctions d’exploitation hors du guide quotidien

Les opérations suivantes existent mais relèvent aujourd’hui des commandes ou
de l’exploitation, et non d’un parcours utilisateur ordinaire :

- créer une école et attribuer une direction de secours ;
- charger ou actualiser le référentiel de compétences ;
- diagnostiquer le déploiement et le stockage objet ;
- sauvegarder et restaurer PostgreSQL et les médias ;
- initialiser ou réinitialiser un atelier pédagogique fictif.

Elles restent documentées dans les rubriques [DSI]({{< relref "/dsi/" >}}) et
[Conception]({{< relref "/conception/" >}}), sans être mélangées aux gestes
quotidiens des équipes pédagogiques.

## Bilan de couverture

Les captures reproductibles existantes couvrent déjà la connexion, une classe,
les acquisitions, un carnet, la gestion de l’école, les collaborateurs, les
fonctions de l’équipe, les invitations et plusieurs différences de périmètre.

Les formulaires qui apportent une information nouvelle sont désormais couverts
par des cadrages ciblés : création d’une classe, composition d’une classe, trace
avec photographie, bilan, préparation des PDF et remplacement d’un responsable.
Ils sont déclarés dans la configuration YAML fictive commune et rejoués par le
même scénario Playwright que les captures des rôles. Une capture n’est pas
ajoutée lorsqu’un court texte suffit.

Le contrôle automatique du guide vérifie désormais, avant les captures en CI :

- les métadonnées nécessaires à la recherche par intention et aux entrées par
  rôle ;
- l’existence des cibles de liens internes et des renvois vers la documentation
  détaillée des autorisations ;
- la déclaration YAML de chaque capture utilisée et l’utilisation effective de
  chaque capture propre au guide ;
- la présence d’un texte alternatif et d’une légende pour chaque illustration.

Hugo conserve en complément son contrôle strict de construction, puis
Playwright régénère les images et le vérificateur d’images contrôle inventaire,
dimensions et budget total.

## Écarts restant ouverts

Le guide ne présente pas comme disponibles les parcours que l’interface ne
propose pas encore : choix entre plusieurs écoles et archivage d’une
classe. La création d’une
trace vide reste techniquement acceptée et est signalée dans la fiche
concernée. Les opérations d’exploitation restent séparées des gestes
quotidiens.

Les images et phrases proposées peuvent être adaptées. Les libellés et le
masquage des compétences disposent maintenant de leur propre parcours annuel ;
les ajouts locaux disposent d'un parcours de création et de reprise explicite ;
les correspondances explicites sont consultables sans transfert de réussite. Les images
fournies sont facultatives et ne couvrent que quelques compétences.

Les fiches d’invitation, de compte et d’affectation ont été relues après la
phase d’authentification (reprise #G6b) : fonction préparée dès l’invitation,
changement de mot de passe d’un compte connecté, blocage après échecs, message
d’un compte sans fonction et sessions fermées après un changement de mot de
passe.

## Référentiel de classe

| Je voudrais… | Pour qui ? | État | Limite |
| --- | --- | --- | --- |
| Relier deux compétences | Responsable ou direction ; consultation selon les droits de classe | Disponible | Liens orientés annuels ; aucun transfert automatique de suivi ou de média. |
| [Ajouter ou reprendre une compétence]({{< relref "/guide/eleves-classes/ajouter-competences" >}}) | Responsable ou direction selon le point d’entrée | Disponible | Saisie collective, fiche élève ou Compétences. Suivi commun ou ciblé selon les droits ; aucune réussite copiée lors d’une reprise. |
| [Recevoir un ZIP de compétences]({{< relref "/guide/eleves-classes/importer-zip-competences" >}}) | Responsable de classe | Disponible | Ajouter au référentiel de la classe ou à son catalogue. Aperçu avant confirmation. |
| Rechercher et organiser les compétences de la classe | Responsable ou direction | Disponible | Filtres, déplacement et masquage selon les droits ; observations conservées. |
| Organiser les rubriques | Responsable ou direction | Disponible | Ordre, noms et visibilité de la classe pour cette année. |
| Adapter les libellés et masquer des compétences | Responsable ou direction | Disponible | Choix annuels séparés ; même apprentissage et ancien parcours conservés. |
| Consulter les référentiels | Intervenants de la classe | Disponible | Lecture seule, textes sources ou présentation adaptée ; aucune adoption. |
| Choisir une base autorisée | Responsable ou direction | Disponible | Avancé, avertissement orange et mot de passe pour changer avant saisies ; premier choix proposé ordinaire. |
| Changer de base après des saisies | Responsable ou direction | Disponible | Interdit par défaut ; accords application, école et classe, avertissements rouges et mots de passe ; exception de classe consommée après un changement. |
| Proposer ou limiter les bases pour l’école | Direction | Disponible | Avancé, choix annuels, aperçu puis mot de passe ; aucune bascule des classes. |
| Publier le catalogue et les autorisations de l’application | Administration | Interne | Commandes techniques ; aucun écran enseignant annoncé. |

Voir [les choix de l’école]({{< relref "/guide/eleves-classes/referentiels-ecole" >}}) et
[choisir le référentiel d'une classe]({{< relref "/guide/eleves-classes/choisir-referentiel" >}}).

Voir [adapter les libellés et masquer des compétences]({{< relref "/guide/eleves-classes/adapter-competences" >}}).

Voir [ajouter ou reprendre une compétence]({{< relref "/guide/eleves-classes/ajouter-competences" >}}) et [organiser les rubriques de la classe]({{< relref "/guide/eleves-classes/organiser-rubriques" >}}).

Voir [relier deux compétences]({{< relref "/guide/eleves-classes/relier-competences" >}}).

## Dans le navigateur

L’[application dans le navigateur]({{< relref "/guide/local/essayer-navigateur.md" >}}) propose
l’export/import du ZIP autonome, la vérification avant confirmation, une
impression PDF par le navigateur et des mises à jour avec état de récupération.
Ses limites sont indiquées dans la fiche : volume de données, impression groupée
et fonctionnement à vérifier sur votre appareil. Les procédures du
programme installé et du mode hébergé restent leurs références respectives.

## Démarrage et conservation des données

Les [deux parcours]({{< relref "/demarrer/" >}}) distinguent l’accès au service
de l’école de l’utilisation sur cet appareil. Les comptes et droits restent
individuels dans les deux cas. ZIP et restauration sont communs aux usages locaux ;
l’impression navigateur produit un document groupé, tandis que le programme et
le service peuvent générer un ZIP de PDF séparés.

Le formulaire initial avec première classe est livré dans le code actuel ; sa
disponibilité dépend de la version effectivement publiée. L’école fictive téléchargeable
et l’espace d’essai distinct sont décrits dans [Essayer]({{< relref "/demonstration/" >}}),
avec les précautions pour les versions antérieures, dont le programme 0.7.
L’ouverture d’une [copie du ZIP à vérifier]({{< relref "/guide/local/verifier-zip" >}})
est également livrée dans le code actuel ; sa disponibilité dépend de la publication.
Les [vérifications sur appareil]({{< relref "/guide/local/verifier-appareil" >}})
recueillent les retours sans constituer une campagne préalable obligatoire.
