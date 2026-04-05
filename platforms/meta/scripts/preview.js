#!/usr/bin/env node
import { readFileSync, readdirSync, existsSync } from 'fs';
import { resolve, join, basename } from 'path';

const campaignDir = process.argv[2];

if (!campaignDir) {
  console.error('Usage: npm run preview -- <chemin-campagne>');
  process.exit(1);
}

const root = resolve(campaignDir);

function loadJson(path) {
  return JSON.parse(readFileSync(path, 'utf-8'));
}

const campaign = loadJson(join(root, 'campaign.json'));
console.log(`\n═══════════════════════════════════════`);
console.log(`📦 CAMPAGNE: ${campaign.name}`);
console.log(`   Objectif: ${campaign.objective}`);
console.log(`   Budget: ${(campaign.daily_budget / 100).toFixed(2)}€/jour`);
console.log(`   Statut: ${campaign.status}`);
console.log(`   Stratégie: ${campaign.bid_strategy}`);

const adsetsDir = join(root, 'adsets');
if (existsSync(adsetsDir)) {
  const files = readdirSync(adsetsDir).filter((f) => f.endsWith('.json'));
  for (const file of files) {
    const adset = loadJson(join(adsetsDir, file));
    console.log(`\n   🎯 ADSET: ${adset.name}`);
    console.log(`      Budget: ${(adset.daily_budget / 100).toFixed(2)}€/jour`);
    console.log(`      Opti: ${adset.optimization_goal}`);
    console.log(`      Ciblage: ${adset.targeting.geo_locations.countries.join(', ')} | ${adset.targeting.age_min}-${adset.targeting.age_max} ans`);
    console.log(`      Placements: ${adset.targeting.publisher_platforms.join(', ')}`);
  }
}

const adsDir = join(root, 'ads');
if (existsSync(adsDir)) {
  const files = readdirSync(adsDir).filter((f) => f.endsWith('.json'));
  for (const file of files) {
    const ad = loadJson(join(adsDir, file));
    console.log(`\n   🖼  AD: ${ad.name}`);
    console.log(`      → AdSet: ${ad.adset}`);
    console.log(`      Titre: "${ad.creative.title}"`);
    console.log(`      Texte: "${ad.creative.body}"`);
    console.log(`      CTA: ${ad.creative.call_to_action}`);
    console.log(`      URL: ${ad.creative.link_url}`);
    console.log(`      Media: ${ad.creative.media.type} — ${ad.creative.media.path}`);
  }
}

console.log(`\n═══════════════════════════════════════\n`);
