# Carte collaborative – Myravande

Une page web où l'on survole les cases pour voir leur numéro. Chacun peut la mettre à jour en déposant une capture d'écran de sa carte : tout le reste est automatique.

## Mettre à jour la carte (pour les membres du groupe)

1. Faites une capture d'écran de votre carte du jeu (le zoom n'a pas d'importance, mais gardez des hexagones bien visibles).
2. Nommez le fichier **AAAA-MM-JJ_Pseudo.png**, par exemple `2026-11-24_Kakita.png` (date de la capture, puis votre pseudo).
3. Sur le dépôt GitHub, ouvrez le dossier **captures**, puis **nouvelles**.
4. Cliquez sur **Add file → Upload files**, glissez l'image, puis cliquez sur **Commit changes** (bouton vert).
5. Attendez 2 à 3 minutes, puis rechargez la page de la carte (Ctrl+F5).

Si la capture n'a pas pu être recalée (image trop zoomée, trop peu de carte visible), elle est déplacée dans `captures/refusees` et la carte reste inchangée. Le détail est dans l'onglet **Actions** du dépôt : cliquez sur la dernière ligne, puis sur « maj », et lisez la rubrique « Rapport ».

En cas de désaccord entre deux captures, la plus récente l'emporte et l'ancienne valeur est gardée dans l'historique de la case (case entourée d'orange avec « Changements »).

## Installation (une seule fois, par le responsable)

1. Créez un compte gratuit sur https://github.com (« Sign up »).
2. Cliquez sur **+ → New repository**. Nom : `carte-myravande`. Choisissez **Public** (voir la remarque ci-dessous), puis **Create repository**.
3. Sur la page du dépôt vide, cliquez sur **uploading an existing file** et glissez **tout le contenu du dossier décompressé** (pas le .zip lui-même). Attention : le dossier caché `.github` doit être envoyé aussi ; si votre navigateur ne le glisse pas, voir « Dépannage » ci-dessous. Cliquez sur **Commit changes**.
4. **Settings → Pages** : sous « Build and deployment », choisissez Source **Deploy from a branch**, Branch **main**, dossier **/docs**, puis **Save**. Au bout d'une ou deux minutes, l'adresse de la carte s'affiche en haut de cette page.
5. **Settings → Actions → General** : dans « Workflow permissions », cochez **Read and write permissions**, puis **Save**.
6. **Settings → Collaborators → Add people** : invitez les membres du groupe (ils doivent avoir un compte GitHub gratuit). C'est gratuit et sans limite de nombre.
7. Test : déposez une capture dans `captures/nouvelles` comme décrit plus haut.

## Noms des zones

Les noms affichés sur la carte sont dans le fichier `captures/nouvelles/noms-des-zones.txt`, une ligne par zone : `Nom = x;y` (x;y est la case au centre du nom). Pour ajouter ou corriger un nom : ouvrez ce fichier sur GitHub, cliquez sur le crayon, modifiez, puis **Commit changes**. La carte se met à jour toute seule en 2 à 3 minutes. Ne déplacez pas et ne renommez pas ce fichier.

## Notes sur les cases (clés, parchemins, contenu des coffres)

Elles sont dans le fichier `captures/nouvelles/notes-des-cases.txt`, une ligne par note, colonnes séparées par « | » :
`Emplacement | Objet | Utilité | Statut | Commentaire | Trouvé par | Date`
L'emplacement est un numéro de case (par exemple `17;11`) et peut rester vide. Pour ajouter une note : ouvrez le fichier sur GitHub, cliquez sur le crayon, ajoutez une ligne, puis **Commit changes**. Sur la carte, une pastille jaune « ! » marque la case, et le bouton **Notes** liste tout.

## Icônes

Les bivouacs, entrées de caverne, coffres, coffres scellés et coffres ouverts sont lus automatiquement sur chaque capture. Pour qu'une icône soit bien lue, la capture doit être assez zoomée (hexagones d'au moins 15 pixels de haut). Une capture plus récente remplace les icônes des cases qu'elle montre bien. Les icônes cachées sous un nom de zone ne sont pas lues.

## Tunnels et liaisons

Les tunnels (pointillés) et les liaisons en tirets sont enregistrés dans `carte/carte.json`, rubrique `liens` : une ligne par lien, avec ses deux cases d'extrémité. Ils ne sont pas détectés automatiquement lors d'une mise à jour. Quand une capture montre un nouveau tunnel, demandez à Claude de l'ajouter : il suffit de lui donner la capture.

## À savoir

- **Public ou privé** : avec un compte gratuit, la page web n'est disponible que si le dépôt est public. Tout le monde pourra alors voir la carte et les captures si on lui donne l'adresse, mais seuls les collaborateurs invités peuvent la modifier. Pour garder le dépôt privé avec une page privée, il faut un abonnement payant (GitHub Pro, environ 4 $/mois).
- **Coût** : gratuit. Une mise à jour consomme environ 1 minute des 2 000 minutes mensuelles offertes.
- **Revenir en arrière** : toute modification est conservée. Dans l'onglet **Commits**, on peut annuler une mise à jour.
- **Dates** : si le nom du fichier ne commence pas par la date, la date du jour est utilisée et marquée « estimée ».

## Dépannage

- *Le dossier `.github` n'est pas envoyé* : sur le dépôt, **Add file → Create new file**, tapez `.github/workflows/maj-carte.yml` comme nom, collez le contenu du fichier du même nom, puis **Commit**.
- *Rien ne se passe après un dépôt* : onglet **Actions**. Une croix rouge indique une erreur ; cliquez dessus et copiez le message pour le montrer à Claude.
- *Une zone de la carte est fausse* : redéposez une capture plus récente qui la montre bien.

## Contenu technique (inutile pour l'utilisation courante)

- `carte/` : les données (cases, terrains, historique, mosaïque).
- `docs/` : la page web publiée.
- `maj_carte.py` : lit une capture et la fusionne dans `carte/`.
- `traiter_images.py` : traite les images de `captures/nouvelles`, puis régénère `docs/`.
- `.github/workflows/maj-carte.yml` : lance le traitement à chaque dépôt d'image.


## Les grottes

Chaque grotte est une image affichée en grand quand on clique sur « Grottes » (ou sur « voir la grotte » depuis sa case d'entrée, marquée d'un rond bleu « G »).

1. Déposez l'image de la grotte dans le dossier `captures/nouvelles/grottes/` (Add file, Upload files).
2. Ouvrez `captures/nouvelles/liste-des-grottes.txt` (crayon) et ajoutez une ligne : `Nom | x;y de l'entrée | nom-du-fichier.png | commentaire`.
3. Commit changes : la page se met à jour toute seule en une minute environ.

## Objets de collection

Ils sont dans `captures/nouvelles/notes-des-cases.txt`, comme les autres notes.

## Imposer le terrain d'une case

Ouvrez `captures/nouvelles/terrains-manuels.txt` (crayon), ajoutez une ligne `x;y = Terrain` (par exemple `-32;18 = Montagne`), puis Commit changes. Ces cases sont prioritaires sur les captures.

## Modifier une case depuis la carte

Cliquez sur une case, puis sur « ✏️ Modifier cette case » dans la barre du bas. Choisissez le terrain, l'icône et/ou ajoutez une note, puis « Envoyer la modification » : GitHub s'ouvre avec la demande déjà remplie, il suffit de cliquer sur « Submit new issue ». Une automatisation (fichier `.github/workflows/edition.yml`) applique la modification et met la carte à jour en une minute environ. Seuls le propriétaire du dépôt et ses collaborateurs (Settings, Collaborators) sont pris en compte.

Les fichiers `terrains-manuels.txt` et `icones-manuelles.txt` de `captures/nouvelles/` gardent la trace de ces corrections ; on peut aussi les modifier à la main.

## Importer la carte SVG du jeu (méthode exacte)
1. Dans le jeu, ouvrir l'Inspecteur (F12), clic droit sur la balise `<svg class="carte-svg">` → Copier → HTML externe.
2. Coller dans un fichier texte nommé `AAAA-MM-JJ_Pseudo.txt` et le déposer dans `captures/nouvelles/`.
3. La carte met à jour terrains, brouillard, icônes, coffres, tunnels, tyroliennes, territoires fermés et positions des personnages (le plus récent l'emporte).
