# Meta Ads — Du Ads Manager au Terminal

Guide pour passer de la creation manuelle dans Ads Manager a un workflow pilote depuis le terminal. Toutes les campagnes sont poussees en statut **PAUSED** — la publication reste toujours une action manuelle dans Ads Manager.

---

## 1. Obtenir un acces API Meta

Tu as deja un acces admin sur Ads Manager et tu as deja cree ton app Meta (`keeo marketing app`). Il reste a configurer le **cas d'utilisation** Marketing API, generer un token, et publier l'app.

> **Note importante (2026)** — Meta a remplace l'ancien flow `Ajouter un produit > Marketing API` par un systeme de **cas d'utilisation** ("Use Cases"). C'est ce que tu vois dans ton tableau de bord avec les entrees "Personnaliser le cas d'utilisation Creer et gerer les publicites avec l'API Marketing", etc. Le principe : tu choisis ce que ton app doit faire, et Meta active automatiquement les permissions et endpoints necessaires.

### 1.1 Configurer le cas d'utilisation "Creer et gerer les publicites"

Depuis ton tableau de bord ([developers.facebook.com/apps](https://developers.facebook.com/apps) > `keeo marketing app`) :

1. Dans **Personnalisation de l'application et conditions requises**, clique sur **Personnaliser le cas d'utilisation Creer et gerer les publicites avec l'API Marketing**
2. Tu arrives sur l'ecran de configuration du use case. Tu vas y voir les permissions disponibles. Demande/active :
   - `ads_management` — creer et modifier campagnes, adsets, ads (ce dont on a besoin pour le push)
   - `ads_read` — lire campagnes, statuts, insights (pour la commande `status`)
   - `business_management` — necessaire si tu manipules des assets via le Business Manager
   - `pages_read_engagement` — pour creer des creatives qui utilisent ta page Facebook
3. Pour chaque permission, **clique sur "Ajouter"** ou **"Demander l'autorisation"**

> Tu peux aussi activer les autres cas d'utilisation listes selon tes besoins futurs :
> - **Mesurer des donnees de performance publicitaire** (uniquement reporting)
> - **Capturer et gerer les prospects publicitaires** (lead ads)
> - **Gerer les publicites pour application** (app install ads)

### 1.2 Niveaux d'acces : Standard vs Advanced

Apres avoir ajoute les permissions, chacune est en **Acces standard** par defaut :

- **Acces standard** : tu peux uniquement agir sur les comptes publicitaires que tu **possedes ou administres** dans ton Business Manager. **C'est suffisant pour ton cas** (tu pousses des campagnes sur ton propre compte).
- **Acces avance** : necessaire seulement si tu construis une app qui agit sur les comptes d'autres entreprises (multi-clients). Demande un App Review Meta.

> Pour Keeo, reste en **Acces standard**. Pas besoin d'app review.

### 1.3 Publier l'app

Sur ta capture, tu as **"Non publiee"** dans la sidebar a cote de **Publier**. Une app non publiee fonctionne en mode developpement : seuls les utilisateurs ajoutes en role (admin/dev/testeur) peuvent l'utiliser. **Pour ton usage perso ou interne Keeo, c'est OK et tu n'as pas besoin de publier.**

Tu auras besoin de publier l'app uniquement si :
- D'autres personnes en dehors des roles assignes doivent generer un token via OAuth
- Tu fais une integration multi-clients

Si tu publies plus tard : Meta exigera une politique de confidentialite, une icone, un App Review pour les permissions avancees, etc.

### 1.4 Renseigner les informations de base

Avant de generer un token, complete les **Parametres de l'app > Parametres de base** :
- **Nom d'affichage**, **email de contact**
- **URL de politique de confidentialite** (obligatoire meme en mode dev pour certaines actions)
- **Categorie de l'app** : "Business and Pages"

Recupere aussi sur cette page :
- **App ID** → `META_APP_ID`
- **App Secret** (clique "Afficher") → `META_APP_SECRET`

### 1.5 Generer un token d'acces

Trois options, du plus simple au plus robuste :

**Option A — Token court (test rapide)**
1. Va dans [Graph API Explorer](https://developers.facebook.com/tools/explorer/)
2. **Meta App** : selectionne `keeo marketing app`
3. **User or Page** : selectionne ton utilisateur
4. **Permissions** : ajoute `ads_management`, `ads_read`, `business_management`, `pages_read_engagement`
5. Clique **Generate Access Token** → tu obtiens un token user de ~1h

**Option B — Token long (60 jours, recommande pour le dev)**
1. Genere d'abord un token court (option A)
2. Va dans [Access Token Debugger](https://developers.facebook.com/tools/debug/accesstoken/)
3. Colle ton token, clique **Debug**, puis **Extend Access Token**
4. Tu obtiens un token valide ~60 jours

**Option C — System User Token (permanent, recommande pour la prod)**
1. Va dans [Business Settings](https://business.facebook.com/settings)
2. **Utilisateurs > Utilisateurs systeme** > **Ajouter** → cree par exemple `keeo-api-bot` (role : Admin)
3. Sur le system user, clique **Ajouter des elements** → ajoute ton **compte publicitaire** et ta **page Facebook** (acces complet)
4. Clique **Generer un nouveau token** → selectionne `keeo marketing app` → coche `ads_management`, `ads_read`, `business_management`, `pages_read_engagement`
5. **Copie le token immediatement** : il ne s'expire pas mais ne sera plus jamais affiche

> Pour Keeo, je recommande l'**Option C** : token permanent, lie a un user systeme dedie, isole de ton compte perso.

### 1.6 Recuperer tes IDs

| ID | Ou le trouver |
|---|---|
| `AD_ACCOUNT_ID` | Ads Manager > menu en bas a gauche, ou dans l'URL : `act_XXXXXXXXXX` |
| `PAGE_ID` | Page Facebook > **A propos** > **Transparence de la Page** > "ID de la Page" |
| `PIXEL_ID` | [Events Manager](https://business.facebook.com/events_manager) > selectionne ton pixel > l'ID est sous le nom |

### 1.7 Tester le token

Avant de configurer le projet, valide rapidement que tout marche :

```bash
curl -G "https://graph.facebook.com/v21.0/me" \
  -d "access_token=TON_TOKEN"
```

Tu dois recevoir ton nom et ton ID utilisateur (ou system user). Puis teste l'acces au compte pub :

```bash
curl -G "https://graph.facebook.com/v21.0/act_XXXXXXXXXX" \
  -d "fields=name,account_status,currency" \
  -d "access_token=TON_TOKEN"
```

Si tu obtiens le nom et la devise du compte, c'est bon.

---

## 2. Configurer le projet

Le projet utilise **Python 3.11+** avec **`uv`** comme gestionnaire de dependances.

```bash
cd platforms/meta
cp .env.example .env
```

Remplis le `.env` :

```env
META_APP_ID=123456789
META_APP_SECRET=abc123...
META_ACCESS_TOKEN=EAAxxxxx...
META_AD_ACCOUNT_ID=act_123456789
META_PAGE_ID=987654321
META_PIXEL_ID=111222333
```

Installe les dependances (depuis la racine du monorepo ou depuis `platforms/meta/`) :

```bash
uv sync
```

`uv` cree automatiquement un venv dans `.venv/` et installe `facebook-business`, `typer`, `python-dotenv` et `rich`.

---

## 3. Structure d'une campagne

Chaque campagne est un dossier sous `campaigns/`. Le mapping avec Ads Manager est direct :

```
campaigns/ma-campagne/
├── campaign.json        ← onglet "Campagne" dans Ads Manager
├── adsets/
│   ├── adset-01.json    ← onglet "Ensemble de publicites"
│   └── adset-02.json
├── ads/
│   ├── ad-01.json       ← onglet "Publicite"
│   └── ad-02.json
└── assets/media/        ← tes fichiers video/image (pas git)
```

C'est la meme hierarchie que dans Ads Manager : **Campagne > AdSet > Ad**, sauf que c'est du JSON au lieu de l'interface graphique.

---

## 4. Creer les fichiers de config

### 4.1 campaign.json

Equivalent de l'ecran de creation de campagne dans Ads Manager.

```json
{
  "name": "Keeo — Q2 2026",
  "objective": "OUTCOME_TRAFFIC",
  "status": "PAUSED",
  "special_ad_categories": [],
  "buying_type": "AUCTION",
  "daily_budget": 5000,
  "bid_strategy": "LOWEST_COST_WITHOUT_CAP"
}
```

**Points cles :**
- `status` : toujours **PAUSED**. On ne publie jamais depuis le terminal.
- `daily_budget` : en **centimes**. 5000 = 50.00€. Meme logique que l'API Marketing.
- `objective` : les valeurs API, pas celles de l'interface. Mapping :

| Ads Manager | API |
|---|---|
| Trafic | `OUTCOME_TRAFFIC` |
| Conversions | `OUTCOME_CONVERSIONS` |
| Notoriete | `OUTCOME_AWARENESS` |
| Interactions | `OUTCOME_ENGAGEMENT` |
| Prospects (leads) | `OUTCOME_LEADS` |
| Ventes | `OUTCOME_SALES` |
| Promo d'app | `OUTCOME_APP_PROMOTION` |

### 4.2 adsets/adset-XX.json

Equivalent de la config d'ensemble de pubs : ciblage, budget, placements.

```json
{
  "name": "FR 25-45 Interets Fitness",
  "status": "PAUSED",
  "optimization_goal": "LINK_CLICKS",
  "billing_event": "IMPRESSIONS",
  "daily_budget": 2500,
  "start_time": "2026-04-15T00:00:00+0200",
  "targeting": {
    "geo_locations": {
      "countries": ["FR"]
    },
    "age_min": 25,
    "age_max": 45,
    "genders": [0],
    "flexible_spec": [
      {
        "interests": [
          { "id": "6003139266461", "name": "Fitness and wellness" }
        ]
      }
    ],
    "publisher_platforms": ["facebook", "instagram"],
    "facebook_positions": ["feed", "story", "reels"],
    "instagram_positions": ["stream", "story", "reels"]
  }
}
```

**Correspondance avec Ads Manager :**
- `geo_locations` → section "Lieux"
- `age_min/age_max` → curseur d'age
- `genders` → 0 = tous, 1 = hommes, 2 = femmes
- `flexible_spec.interests` → champ "Ciblage avance". Pour trouver les IDs d'interets, utilise le [Interest Search API](https://developers.facebook.com/docs/marketing-api/audiences/reference/targeting-search#interests) ou cherche dans l'interface et inspecte les requetes reseau (DevTools)
- `publisher_platforms` → case a cocher placements manuels
- `optimization_goal` : `LINK_CLICKS`, `IMPRESSIONS`, `REACH`, `LANDING_PAGE_VIEWS`, `OFFSITE_CONVERSIONS`

### 4.3 ads/ad-XX.json

Equivalent de l'ecran de creation de pub : creative, texte, CTA.

```json
{
  "name": "Ad — Video Produit v1",
  "status": "PAUSED",
  "adset": "adset-01",
  "creative": {
    "title": "Decouvrez Keeo",
    "body": "La solution qui simplifie votre quotidien.",
    "call_to_action": "LEARN_MORE",
    "link_url": "https://keeo.fr?utm_source=meta&utm_campaign=q2-2026",
    "media": {
      "type": "VIDEO",
      "path": "assets/media/produit-v1.mp4",
      "thumbnail": "assets/media/produit-v1-thumb.jpg"
    }
  }
}
```

**Notes :**
- `adset` : fait reference au nom du fichier adset (sans `.json`). C'est le lien entre l'ad et son ensemble.
- `media.path` : chemin local vers le fichier. Les medias ne sont pas dans git. Tu les places dans `assets/media/` avant le push.
- `call_to_action` : `LEARN_MORE`, `SHOP_NOW`, `SIGN_UP`, `DOWNLOAD`, `CONTACT_US`, `BOOK_TRAVEL`, `SUBSCRIBE`

---

## 5. Workflow

### 5.1 Preview (dry run)

Avant tout push, verifie ta config localement :

```bash
cd platforms/meta
uv run meta preview campaigns/ma-campagne
```

Affiche un resume lisible de toute la campagne (tables Rich colorees) : budget, ciblage, creatives. Rien n'est envoye a Meta.

### 5.2 Push (creation en PAUSED)

```bash
uv run meta push campaigns/ma-campagne
```

Ce que ca fait, dans l'ordre :
1. Cree la **campagne** via le SDK `facebook_business` (equivalent de `POST /{ad_account}/campaigns`)
2. Cree chaque **adset** en le rattachant a la campagne
3. Pour chaque **ad** : cree le **creative** puis l'**ad** en le rattachant a l'adset

Tout est cree en statut **PAUSED** (forcer dans le code meme si tu oublies dans le JSON). Tu retrouves tout dans Ads Manager immediatement apres le push.

### 5.3 Verifier dans Ads Manager

1. Ouvre [Ads Manager](https://adsmanager.facebook.com)
2. Ta campagne apparait en statut "En pause"
3. Verifie le ciblage, les creatives, les budgets
4. Quand tout est bon : **active manuellement** la campagne

### 5.4 Lister les campagnes du compte

```bash
uv run meta status
```

Affiche toutes les campagnes du compte avec leur statut, objectif et budget.

---

## 6. Creer une nouvelle campagne — checklist

```bash
# 1. Copier le template
cp -r campaigns/exemple-campagne campaigns/ma-nouvelle-campagne

# 2. Editer les configs
#    - campaign.json   : nom, objectif, budget
#    - adsets/*.json    : ciblage, placements, budget
#    - ads/*.json       : textes, CTA, lien, reference media

# 3. Placer les medias
#    Copier tes videos/images dans assets/media/

# 4. Verifier
uv run meta preview campaigns/ma-nouvelle-campagne

# 5. Pousser
uv run meta push campaigns/ma-nouvelle-campagne

# 6. Activer dans Ads Manager (manuellement)
```

---

## 7. Limites et points d'attention

- **Upload media** : le script actuel passe les references media dans le creative mais n'upload pas les fichiers video/image automatiquement vers Meta. Pour l'instant, upload tes medias via Ads Manager ou via l'endpoint `POST /{ad_account}/advideos` separement. C'est un axe d'amelioration prevu.
- **Token expiration** : si tu utilises un token Graph Explorer, il expire apres ~60 jours. Passe a un System User token en production.
- **Rate limits** : l'API Marketing a des quotas. Pour un usage normal (quelques campagnes/jour), pas de souci. Si tu scriptes en masse, surveille les headers `x-business-use-case-usage`.
- **Pas de rollback** : si le push echoue a mi-chemin (ex: campagne creee mais erreur sur un adset), les objets deja crees restent dans ton compte. Supprime-les manuellement dans Ads Manager.
- **Audiences custom** : pas encore supporte dans les JSON. Pour utiliser des audiences custom ou lookalike, ajoute le champ `custom_audiences` dans le targeting de l'adset avec l'ID de l'audience.
