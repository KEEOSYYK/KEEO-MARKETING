#!/usr/bin/env node
import { readFileSync, readdirSync, existsSync } from 'fs';
import { resolve, join, basename } from 'path';
import { createCampaign, createAdSet, createAdCreative, createAd } from '../lib/meta-api.js';

const campaignDir = process.argv[2];

if (!campaignDir) {
  console.error('Usage: npm run push -- <chemin-campagne>');
  console.error('Ex:    npm run push -- campaigns/exemple-campagne');
  process.exit(1);
}

const root = resolve(campaignDir);

function loadJson(path) {
  return JSON.parse(readFileSync(path, 'utf-8'));
}

async function main() {
  // 1. Créer la campagne
  const campaignConfig = loadJson(join(root, 'campaign.json'));
  console.log(`\n📦 Campagne: ${campaignConfig.name}`);

  const { notes, daily_budget, ...campaignParams } = campaignConfig;
  const campaign = await createCampaign({
    ...campaignParams,
    daily_budget: daily_budget,
  });
  console.log(`   ✓ Campagne créée — ID: ${campaign.id}`);

  // 2. Créer les ad sets
  const adsetsDir = join(root, 'adsets');
  if (!existsSync(adsetsDir)) {
    console.log('   Aucun adset trouvé, campagne créée sans adsets.');
    return;
  }

  const adsetFiles = readdirSync(adsetsDir).filter((f) => f.endsWith('.json'));
  const adsetMap = {};

  for (const file of adsetFiles) {
    const adsetConfig = loadJson(join(adsetsDir, file));
    const adsetKey = basename(file, '.json');
    console.log(`\n   🎯 AdSet: ${adsetConfig.name}`);

    const { notes: _, daily_budget: adsetBudget, ...adsetParams } = adsetConfig;
    const adset = await createAdSet(campaign.id, {
      ...adsetParams,
      daily_budget: adsetBudget,
    });
    adsetMap[adsetKey] = adset.id;
    console.log(`      ✓ AdSet créé — ID: ${adset.id}`);
  }

  // 3. Créer les ads
  const adsDir = join(root, 'ads');
  if (!existsSync(adsDir)) {
    console.log('\n   Aucune ad trouvée.');
    return;
  }

  const adFiles = readdirSync(adsDir).filter((f) => f.endsWith('.json'));

  for (const file of adFiles) {
    const adConfig = loadJson(join(adsDir, file));
    console.log(`\n   🖼  Ad: ${adConfig.name}`);

    const adsetId = adsetMap[adConfig.adset];
    if (!adsetId) {
      console.error(`      ✗ AdSet "${adConfig.adset}" introuvable, ad ignorée.`);
      continue;
    }

    // Créer le creative
    const creative = await createAdCreative({
      name: `Creative — ${adConfig.name}`,
      object_story_spec: {
        page_id: process.env.META_PAGE_ID,
        link_data: {
          message: adConfig.creative.body,
          link: adConfig.creative.link_url,
          name: adConfig.creative.title,
          call_to_action: {
            type: adConfig.creative.call_to_action,
          },
        },
      },
    });
    console.log(`      ✓ Creative créé — ID: ${creative.id}`);

    // Créer l'ad
    const ad = await createAd(adsetId, creative.id, {
      name: adConfig.name,
      status: adConfig.status,
    });
    console.log(`      ✓ Ad créée — ID: ${ad.id}`);
  }

  console.log('\n✅ Push terminé.\n');
}

main().catch((err) => {
  console.error('\n❌ Erreur:', err.message);
  process.exit(1);
});
