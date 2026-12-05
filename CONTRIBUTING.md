# Contribuer à Petits Pas

Merci de l'intérêt porté à Petits Pas. Le projet accueille les corrections,
les propositions fonctionnelles, les retours d'usage et les contributions au
code ou à la documentation.

## Diagnostiquer un téléchargement du socle en CI

En cas de HTTP 502 sur le wheel, lancer manuellement `diagnostic-wheel` dans
le pipeline Inria concerné. Ce job utilise la même image Python et le même
profil de runners que les tests, sans installation de dépendances. Il relève
les DNS, la présence de variables proxy (sans leurs valeurs), les hôtes des
redirections et quelques en-têtes HTTP. Il compare l’URL épinglée à une requête
distincte avec `no-cache` et vérifie l’empreinte du wheel reçu. Les sondes PyPI
et GitHub servent de témoins. Un échec DNS local peut coexister avec un accès
HTTP fonctionnel lorsque le proxy résout lui-même les noms.

Le job finit en échec si l’URL exacte ne fournit pas le wheel attendu, même si
la requête distincte fonctionne. Il est facultatif et ne participe pas à la
qualification ; les tests, constructions et contrôles de publication restent
obligatoires. Une différence entre les deux requêtes suggère un effet de cache
ou de routage, sans suffire à identifier son responsable. Ne pas adopter la
variante de diagnostic comme URL de dépendance sans analyser les résultats.

Le script s’exécute aussi depuis la racine :
`python3 scripts/diagnostiquer-wheel.py`. Il ne conserve aucun téléchargement.

## Licence des contributions

Sauf mention explicite acceptée avant la contribution, toute contribution au
code est proposée sous la licence `AGPL-3.0-or-later` et toute contribution à
la documentation publique sous la licence `CC-BY-SA-4.0`.

En soumettant une contribution, son auteur confirme qu'il a le droit de la
publier sous la licence correspondante. Aucun transfert de copyright n'est
demandé.

Les photographies, productions d'enfants, données d'établissement ou autres
données personnelles ne doivent jamais être ajoutées au dépôt. Les exemples,
tests, démonstrations et captures doivent employer exclusivement des données
fictives.

## Vérifications

Avant de proposer une modification, exécuter lorsque cela s'applique :

```sh
python3 manage.py collectstatic --noinput
python3 manage.py test --settings=carnet.settings_tests --durations 30 --timing
python3 manage.py makemigrations --check --dry-run
bash -n start-atelier.sh start-persistent.sh start-render.sh scripts/*.sh
hugo --source site --minify
git diff --check
```

`carnet.settings_tests` accélère uniquement le hachage des mots de passe
fictifs. Il doit être choisi explicitement : ne pas l'utiliser pour lancer
le service, préparer une école ou construire une distribution. Les tests
d'authentification ordinaire et le scénario d'export complet d'école gardent
le hachage Django par défaut ; les sous-processus d'export utilisent
`carnet.settings`. Pour comparer avec les paramètres habituels, omettre
`--settings=carnet.settings_tests`.

`--durations 30` affiche les trente tests les plus lents ; `--timing`
distingue notamment la préparation des bases de leur utilisation. Les fixtures
de classe ne sont pas attribuées à chaque durée individuelle. Comparer les
durées à environnement équivalent.

Les tests de scripts ne sont pas découverts par `manage.py test`. La CI
exécute leurs commandes dédiées : notamment
`python3 -m unittest discover -s scripts -p test_version_application.py`
dans les jobs Django, et
`node --test scripts/test_transport_pwa.cjs scripts/test_classement_competence.cjs`
dans le job PWA, qui dispose déjà de Node.

Les vérifications GitLab marquées `interruptible` peuvent être annulées
lorsqu'un nouveau commit arrive sur la même branche. Les déploiements de
vérification et les publications ne le sont pas. Sur GitHub, une nouvelle
construction de la même branche remplace la précédente ; les constructions
de tags ne sont pas annulées automatiquement.


Pour une évolution du socle, utiliser aussi QUALIFICATION.md de pas-communs :
la recette vérifie code et ressources importés contre le wheel et les deux
adoptions épinglées. Elle ne fait aucune installation. Sous Guix, les outils
peuvent venir de l'environnement et le candidat être extrait dans un dossier
privé placé dans PYTHONPATH. Les versions Python des profils restent distinctes.

Pour la consommation TOTP : `python3 scripts/qualifier-totp.py` crée une vraie
SQLite temporaire et exerce deux connexions concurrentes, la réinitialisation
pendant calcul et le verrouillage. Le job Django GitLab le lance dans les deux
profils de dépendances ; les tests ordinaires exercent aussi PostgreSQL.

## Démonstration locale réutilisable

Avec direnv, copier les profils souhaités depuis la racine du dépôt :

```bash
test -e .envrc || cp .envrc.example .envrc
test -e .envrc.demo || cp .envrc.demo.example .envrc.demo
direnv allow
```

Le profil Guix reste versionné dans `.envrc.guix`. Un environnement Python
déjà prêt peut retirer l'appel à ce profil dans son `.envrc` local.
Le profil `.envrc.demo` reprend les variables de la recette Render locale,
avec un dossier stable, `CARNET_PORT` (8005) pour Django et
`CARNET_PORT_PWA` (8006) pour Petits Pas dans le navigateur. Les deux fichiers locaux sont
ignorés par Git. Pour une installation ordinaire, laisser le profil de
démo absent. Si Git suivait l'ancien `.envrc`, sauvegarder ses modifications
locales avant d'appliquer le patch de transition, puis les reporter dans
le nouveau fichier local.

Ce profil vise un seul dossier actif de données fictives. Pour préparer ou
remettre à neuf cette démo, arrêter le serveur puis choisir une recette :

```bash
python3 manage.py preparer_demo_locale --neuve
python3 manage.py preparer_demo_locale --neuve --avec-grist
python3 manage.py preparer_demo_locale --neuve --avec-grist --zips
```

Exécuter une seule de ces lignes. La commande prépare le nouveau jeu en
appliquant les migrations avant de basculer le dossier actif. L’ancienne
base et ses médias restent dans le dossier voisin daté, indiqué à l’écran.
La clé locale est reprise. Après une évolution du jeu de données fictives,
relancer la recette souhaitée. Pour une simple migration, garder la démo
active et utiliser `migrate`. Un redémarrage se fait avec
`python3 manage.py runserver "127.0.0.1:$CARNET_PORT"`.

`--avec-grist` inscrit le catalogue d’essai de Petits Pas au niveau de
l’école. Pour ajouter d’autres catalogues, répéter `--catalogue-grist URL`.
La commande lit leur description, sans publication dans Grist. Les éditions
restent à importer depuis l’interface. Si le profil fixe encore
`CARNET_ESPACE_ESSAI=oui`, retirer ce réglage pour que l’affichage du
catalogue fourni dépende de `--avec-grist`.

Pour publier les scénarios fictifs dans les documents de recette et relancer
la démo, renseigner dans `.envrc.demo` les variables
`CARNET_GRIST_DEMO_URL` (Échange), `CARNET_GRIST_TEMPORAIRE_URL` (Éditions)
et `CARNET_GRIST_ATTENTION_URL` (Adaptations), puis lancer :

```bash
python3 manage.py preparer_demo_locale --neuve --publier-grist-demo --zips
```

Éditions est inscrit au niveau de l’école, Adaptations pour Les Coccinelles.
L’espace d’échange reste à rejoindre depuis l’interface. Les Coccinelles
reçoivent aussi l’édition 1 du référentiel de recette ZIP. L’édition 2 se
trouve parmi les fichiers à importer. Les destinations Grist sont vierges
au premier envoi, puis reconnues par leur marqueur de scénario. Pour
publier le catalogue public, utiliser séparément la commande
`preparer_catalogues_grist_recette --essai URL --ecrire`.

`python3 manage.py preparer_demo_locale --zips` régénère seulement les
fichiers de recette dans `/tmp/petits-pas-zips/` : une sélection et les
éditions 1 et 2 du même référentiel. Les autres fichiers du dossier sont
conservés.

### Republier ou remettre à zéro les documents Grist

Pour republier les trois scénarios de recette sans reconstruire la démo
locale, charger `.envrc.demo` et exécuter :

```bash
python3 manage.py preparer_catalogues_grist_recette \
  --demo "$CARNET_GRIST_DEMO_URL" \
  --temporaire "$CARNET_GRIST_TEMPORAIRE_URL" \
  --attention "$CARNET_GRIST_ATTENTION_URL" \
  --ecrire
```

Le catalogue d’essai public se republie séparément :

```bash
python3 manage.py preparer_catalogues_grist_recette \
  --essai 'https://grist.numerique.gouv.fr/o/docs/783rkjUx6UQT/Petits-Pas-Catalogue-de-demonstration' \
  --ecrire
```

Une republication ajoute les éditions manquantes et vérifie les éditions
déjà présentes. Un contenu différent pour la même édition peut bloquer la
publication. Les classes et éditions ajoutées pendant les essais restent
dans le document.

Pour repartir à zéro **en conservant les URL**, vérifier dans Grist que
chaque document concerné est bien dédié à la démonstration. Sauvegarder
les essais à conserver, puis supprimer les tables créées par Petits Pas
qui sont présentes dans le document : `Editions`, `PetitsPasEspace`,
`PetitsPasClasses`, `PetitsPasContenus`, `PetitsPasContributions` et
`PetitsPasIcones`. Cette opération efface aussi les publications effectuées
pendant les essais. Le préparateur accepte un document sans tables ou
avec une seule `Table1` vide. Relancer ensuite la commande du scénario
concerné. Effacer les tables Grist ne supprime pas les copies déjà
importées dans les classes ou les écoles.

### Mettre à jour la démo après un patch

Garder le profil démo chargé et appliquer les patches dans l’ordre livré.
Arrêter le serveur si le changement demande un redémarrage ou une migration :

```bash
git am /tmp/patches-petits-pas/<nom-du-patch>.patch
```

Appliquer ensuite les étapes qui correspondent au contenu du patch.

| Changement livré | Mise à jour de la démo locale |
| --- | --- |
| Consignes internes ou configuration CI seules | Vérifier les fichiers concernés. L’application locale et sa base peuvent rester ouvertes. |
| Texte du site ou d’une fiche publique | Exécuter `sh scripts/visualiser-site.sh` ou garder le serveur Hugo ouvert, puis consulter la page concernée sous `http://localhost:1313/`. Réutiliser les captures présentes. |
| Vue, template ou script Django sans migration | Garder la base. Avec `runserver` en mode debug, recharger la page et redémarrer seulement si le serveur ne recharge pas le changement. |
| Parcours du guide intégré dans le navigateur | Suivre « Guide pratique livré avec l’application » dans [pwa/README.md](pwa/README.md#guide-pratique-livré-avec-lapplication). Reconstruire le guide et la PWA du même commit, puis vérifier le parcours sur le port habituel. |
| Migration du modèle de données, y compris une migration de données | Exécuter `python3 manage.py migrate --noinput` pour conserver la base et les essais existants, puis redémarrer. |
| Jeu de données fictives, peuplement initial ou catalogues préchargés modifiés | Exécuter `python3 manage.py preparer_demo_locale --neuve` avec les options voulues pour voir le nouveau jeu. La reconstruction applique déjà les migrations et conserve l’ancienne démo dans un dossier daté. |
| ZIP de recette modifiés | Exécuter `python3 manage.py preparer_demo_locale --zips` pour régénérer les fichiers sans reconstruire la base. En cas de reconstruction, ajouter simplement `--zips` à la commande. |

À tout moment, `python3 manage.py preparer_demo_locale --neuve` permet de
repartir d’une démo neuve. Ajouter `--avec-grist` pour précharger le
catalogue public en lecture et `--zips` pour les archives de recette.
Réserver `--publier-grist-demo` à la publication voulue dans les documents
de recette configurés dans `.envrc.demo`.

```bash
python3 manage.py runserver "127.0.0.1:$CARNET_PORT"
```

Avec
`runserver` et `CARNET_DEBUG=1`, les fichiers statiques sont lus depuis les
sources. Pour un essai local avec Gunicorn, lancer `collectstatic --noinput`
avant Gunicorn. `start-render.sh` sert au démarrage sur une base jetable
vide et lance toujours `preparer_demonstration`.

### Recette locale de Petits Pas dans le navigateur

Pour un patch qui touche cette variante, reconstruire et servir les fichiers
comme indiqué dans le [contrat PWA](pwa/README.md#construire-et-mettre-à-jour).
Le serveur statique utilise `CARNET_PORT_PWA` (8006 par défaut) et peut
tourner en même temps que Django sur `CARNET_PORT` (8005 dans le profil de
démo). Le port et le nom d’hôte doivent rester stables pour retrouver le
stockage de la recette. Pour jouer deux installations indépendantes, ouvrir
la même adresse dans deux profils de navigateur distincts.

## Troisième hébergement : Forge Éducation

Inria reste la référence ; GitHub et la Forge Éducation reçoivent les mêmes
commits et tags. Le dépôt applicatif Éducation est
<https://forge.apps.education.fr/petits-pas/petits-pas> et son auxiliaire Pages
est <https://forge.apps.education.fr/petits-pas/petits-pas-pwa>.

Dans les deux projets, activer **Paramètres → CI/CD → Runners → Activer les
runners d'instance pour ce projet** (et autoriser leur utilisation au niveau
du groupe si nécessaire). Le runner d'instance #385 utilise Kubernetes sous
Linux amd64, accepte les jobs sans étiquette et impose au plus deux heures
par job. La CI sélectionne ce profil sur `forge.apps.education.fr` ; Inria
conserve ses étiquettes `ci.inria.fr` et ses tailles `small` / `medium`.
Aucune variable CI de sélection de runner n'est à créer.

Pour initialiser le miroir vide, depuis le dépôt applicatif local complet,
après application du patch et récupération du main courant :

```sh
git remote add education https://forge.apps.education.fr/petits-pas/petits-pas.git
git push education main
```

Dans un clone de l'auxiliaire Inria `petits-pas-pwa`, ajouter de même le remote
`https://forge.apps.education.fr/petits-pas/petits-pas-pwa.git` et pousser `main`.
À défaut de clone existant, créer sa branche `main` avec uniquement le fichier
`.gitlab-ci.yml` fourni dans `pwa/publication/gitlab-ci.yml` de l'application.
Ne pas copier le code de l'application dans cet auxiliaire.

Vérifier que la branche par défaut des deux projets est `main`, que les deux
projets et les artefacts CI nécessaires à la publication sont publics, puis
suivre `pwa/PUBLICATION.md` pour les réglages Pages et la première publication
d’une branche ou d’un nouveau tag qualifié sur Inria. Le pipeline initial de
l'auxiliaire seul est volontairement filtré. Utiliser l'adresse réellement
indiquée par Pages ; aucune adresse Éducation n'est présumée ici. Cette adresse
possède son propre stockage navigateur : transférer une école par ZIP si besoin.

Pour les mises à jour, pousser `main` sur chaque remote. Pour une nouvelle
version qualifiée, pousser son tag identique sur les trois hébergements. Les
anciens tags peuvent être archivés avec `git push -o ci.skip education --tags`
si cette option est autorisée par l'instance ; cela évite de reconstruire et
republier automatiquement chaque ancienne version lors de l'initialisation.
Ne pas utiliser `git push --mirror` sur un dépôt de travail ordinaire.

Les dépendances épinglées gardent leurs sources actuelles : wheel sur GitHub,
thème Hugo sur Inria, images de conteneurs et runtime PWA externes. Les téléchargements
restent sur GitHub ; les liens PWA du site Éducation visent sa propre publication. Le miroir Éducation
n'est donc pas encore un hébergement indépendant de ces services.
La compatibilité effective des images de publication, ressources mémoire et
durées devra être vérifiée au premier pipeline Kubernetes ; une
configuration valide ne vaut pas qualification du runner distant.

### Publication légère sur Éducation

La CI complète Inria est définie dans `.gitlab/ci/validation.yml` ;
`.gitlab-ci.yml` choisit le profil selon la forge. Tout push de branche ou de
tag sur Éducation lance le profil léger. Pour une reprise manuelle, créer un
pipeline en sélectionnant la branche ou le tag dans **Build → Pipelines → New
pipeline**, ou relancer ses jobs en échec. Ne pas déplacer un tag déjà publié.
Le site Hugo est publié sur branche ou tag numérique ; la PWA habituelle est
publiée sur branche ou tag stable sans suffixe. Les préversions ne la remplacent
pas.

Ordre habituel :

1. Pousser `main` et le tag de version sur Inria et GitHub.
2. Attendre la réussite complète du pipeline Inria du tag et la publication
   de la release GitHub avec ses binaires.
3. Pousser `main`, puis ce seul tag, sur Éducation :

   ```sh
   git push education main
   git push education 0.12.0
   ```

Éducation sélectionne le plus récent pipeline Inria **réussi de la référence et
du SHA exacts**, vérifie l'identité du tag GitHub (ou la présence du commit
GitHub sans tag), importe les captures et l'école
fictive du job `captures-demonstration`, et actualise le catalogue GitHub.
Sur tag, la release attendue doit y figurer. Sans tag, le catalogue est
actualisé avec les releases existantes, sans exiger de nouvelle release.
Une erreur réseau, ou une release attendue absente sur tag, fait échouer la
préparation sans publier un catalogue périmé.
Hugo reconstruit le site pour son URL Pages et le vérificateur de liens contrôle
cette sortie. Les liens d'ouverture de la PWA suivent le paramètre Hugo
`pwaURL`, fixé à `/petits-pas-pwa/` sur Éducation (désactiver les domaines uniques
des projets Pages pour cette configuration).

L'auxiliaire PWA reçoit ensuite la référence et le SHA Éducation, retrouve le pipeline
Inria qualifié correspondant, puis publie le **bundle existant**, sans le
reconstruire. Le préparateur existant vérifie toujours jobs, candidat,
qualification, rapports et empreintes. `publication.json` indique maintenant
`source_api` afin de distinguer la provenance Inria de l'URL publiée Éducation.
Aucun secret ni jeton interforge n'est nécessaire : les API et artefacts source
doivent rester publics.

Les sources sont les artefacts CI Inria, pas une copie de l'URL PWA courante.
Un artefact expiré, inaccessible ou altéré bloque la publication, sans retour
silencieux à une autre version. Les captures expirent après une semaine, les
artefacts PWA après trente jours : pour une publication tardive, relancer les
jobs Inria du tag exact, attendre la réussite de son pipeline, puis relancer
Éducation. Un push trop précoce sur Éducation reste en attente manuelle, selon la procédure
ci-dessous, jusqu'à réussite Inria et, sur tag, publication GitHub. Les sites Hugo et PWA sont deux
publications successives : un échec PWA peut survenir après la mise à jour Hugo ;
relancer alors `pwa-publication`.

Le fichier `.gitlab-ci.yml` de l'auxiliaire `petits-pas-pwa` ne change pas :
il continue d'inclure `pwa/publication/pages.yml` depuis `main` de la même forge.
Pousser le nouveau `main` sur Éducation avant le premier nouveau tag est donc
nécessaire. Les anciens tags n'incluent pas ce profil : ne pas les pousser sans
`ci.skip` pour initialiser l'archive du miroir.

Pour publier ponctuellement sans créer de version, pousser la même branche sur
Inria et GitHub, attendre son pipeline Inria réussi avec les artefacts requis,
puis pousser cette branche sur Éducation :

```sh
git push education main
```

Le pipeline est automatique et met à jour Pages ainsi que la PWA du commit
validé. Il ne prend jamais « le dernier main » à la place du SHA poussé.
Si la branche Inria a avancé depuis, son pipeline réussi du SHA exact reste
sélectionné. Si les règles Inria n'ont pas généré les captures pour ce commit,
lancer un pipeline manuel Inria sur la référence pour produire les artefacts,
puis reprendre la publication Éducation. Cette possibilité de pousser sans tag
est un choix d'usage, pas une restriction de la CI.

### Attente Inria sans échec de publication

Chaque push Éducation lance d'abord `disponibilite-inria`. S'il existe une
validation Inria réussie du SHA et de la référence exacts, le job `publication`
lance automatiquement les quatre tâches dans un pipeline enfant : import,
construction Hugo, publication Pages, puis publication PWA.

Si le commit ou le tag n'a pas encore été poussé, si aucun pipeline n'existe,
ou s'il est encore en cours/en attente, le contrôle termine normalement. Le
pipeline enfant affiche `source-inria` comme **manuel, non lancé**, et les
publications ne démarrent pas. GitLab signale une action manuelle attendue
(`blocked`), sans échec ni avertissement `allow_failure`. Le déclencheur utilise
`strategy: mirror` pour refléter cet état dans le parent (GitLab >= 18.2). Aucun runner n'attend
en boucle et aucune publication précédente n'est remplacée.

Après réussite Inria (et présence de la release GitHub pour un tag), ouvrir le
pipeline enfant depuis `publication`, puis lancer **source-inria** avec le
bouton de lancement et confirmer. Aucun nouveau push n'est nécessaire. L'import
et la publication refont leurs contrôles stricts ; lancer trop tôt peut donc
encore échouer. Le contrôle ne s'actualise pas automatiquement après sa fin.

Un pipeline Inria échoué/annulé, un SHA différent, une API inaccessible ou un
artefact expiré/altéré restent de véritables erreurs. Le job manuel utilise
`allow_failure: false` : son échec après lancement fait échouer la chaîne, au
lieu de transformer toutes les erreurs de publication en avertissements.

### Téléchargement des dépendances en CI

Les profils GitLab et de publication PWA fixent `PIP_RETRIES=10` et
`PIP_TIMEOUT=60` pour mieux supporter les réponses HTTP 502 intermittentes.
Les reprises sont celles du client réseau pip ; aucun test échoué n’est relancé
automatiquement. Les versions et empreintes de `requirements-communs.txt`
restent verrouillées. Si le serveur reste inaccessible après les reprises,
le job échoue normalement : ne pas désactiver HTTPS ni le contrôle du SHA-256.
