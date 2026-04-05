# Meta Ads — Du Ads Manager au Terminal

Guide pour passer de la creation manuelle dans Ads Manager a un workflow pilote depuis le terminal. Toutes les campagnes sont poussees en statut **PAUSED** — la publication reste toujours une action manuelle dans Ads Manager.

---

## 1. Obtenir un acces API Meta

Tu as deja un acces admin sur Ads Manager. Il faut maintenant creer une app Meta pour interagir avec l'API Marketing.

### 1.1 Creer l'app Meta

1. Va sur [developers.facebook.com/apps](https://developers.facebook.com/apps)
2. **Creer une application** > type **Business**
3. Associe-la a ton Business Manager (celui qui gere ton compte publicitaire)

### 1.2 Activer l'API Marketing

1. Dans le dashboard de l'app > **Ajouter un produit** > **Marketing API**
2. Coche les permissions :
   - `ads_management` — creer/modifier campagnes, adsets, ads
   - `ads_read` — lire les stats et statuts
   - `pages_read_engagement` — necessaire pour les creatives qui utilisent ta page

### 1.3 Generer un token d'acces

**Option rapide (dev/test) :**
1. Va dans [Graph API Explorer](https://developers.facebook.com/tools/explorer/)
2. Selectionne ton app
3. Genere un token avec les permissions ci-dessus
4. Clique **Generate Long-Lived Token** (valide ~60 jours)

**Option production (permanent) :**
1. App > **Parametres** > **Basique** : recupere `App ID` et `App Secret`
2. Genere un token systeme via Business Manager :
   Business Settings > System Users > Generate Token
   Ce token n'expire pas.

### 1.4 Recuperer tes IDs

| ID | Ou le trouver |
|---|---|
| `AD_ACCOUNT_ID` | Ads Manager > URL de la barre d'adresse : `act_XXXXXXXXXX` |
| `PAGE_ID` | Page Facebook > A propos > transparence de la page, ou via l'URL |
| `PIXEL_ID` | Events Manager > Data Sources > ID du pixel |

---

## 2. Configurer le projet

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

Installe les dependances :

```bash
npm install
```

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
# depuis platforms/meta/
npm run preview -- campaigns/ma-campagne

# ou depuis la racine du monorepo
npm run meta:preview -- platforms/meta/campaigns/ma-campagne
```

Affiche un resume lisible de toute la campagne : budget, ciblage, creatives. Rien n'est envoye a Meta.

### 5.2 Push (creation en PAUSED)

```bash
npm run push -- campaigns/ma-campagne
```

Ce que ca fait, dans l'ordre :
1. Cree la **campagne** via `POST /{ad_account}/campaigns`
2. Cree chaque **adset** via `POST /{ad_account}/adsets` en le rattachant a la campagne
3. Pour chaque **ad** : cree le **creative** puis l'**ad** en le rattachant a l'adset

Tout est cree en statut **PAUSED**. Tu retrouves tout dans Ads Manager immediatement apres le push.

### 5.3 Verifier dans Ads Manager

1. Ouvre [Ads Manager](https://adsmanager.facebook.com)
2. Ta campagne apparait en statut "En pause"
3. Verifie le ciblage, les creatives, les budgets
4. Quand tout est bon : **active manuellement** la campagne

### 5.4 Lister les campagnes du compte

```bash
npm run status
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
npm run preview -- campaigns/ma-nouvelle-campagne

# 5. Pousser
npm run push -- campaigns/ma-nouvelle-campagne

# 6. Activer dans Ads Manager (manuellement)
```

---

## 7. Limites et points d'attention

- **Upload media** : le script actuel passe les references media dans le creative mais n'upload pas les fichiers video/image automatiquement vers Meta. Pour l'instant, upload tes medias via Ads Manager ou via l'endpoint `POST /{ad_account}/advideos` separement. C'est un axe d'amelioration prevu.
- **Token expiration** : si tu utilises un token Graph Explorer, il expire apres ~60 jours. Passe a un System User token en production.
- **Rate limits** : l'API Marketing a des quotas. Pour un usage normal (quelques campagnes/jour), pas de souci. Si tu scriptes en masse, surveille les headers `x-business-use-case-usage`.
- **Pas de rollback** : si le push echoue a mi-chemin (ex: campagne creee mais erreur sur un adset), les objets deja crees restent dans ton compte. Supprime-les manuellement dans Ads Manager.
- **Audiences custom** : pas encore supporte dans les JSON. Pour utiliser des audiences custom ou lookalike, ajoute le champ `custom_audiences` dans le targeting de l'adset avec l'ID de l'audience.
