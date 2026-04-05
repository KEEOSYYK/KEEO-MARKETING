#!/usr/bin/env node
import { getCampaigns } from '../lib/meta-api.js';

async function main() {
  const { data } = await getCampaigns();

  if (!data || data.length === 0) {
    console.log('Aucune campagne trouvée sur ce compte.');
    return;
  }

  console.log(`\n📊 ${data.length} campagne(s) sur le compte:\n`);

  for (const c of data) {
    const budget = c.daily_budget
      ? `${(c.daily_budget / 100).toFixed(2)}€/jour`
      : c.lifetime_budget
        ? `${(c.lifetime_budget / 100).toFixed(2)}€ lifetime`
        : 'N/A';

    const statusIcon = c.status === 'ACTIVE' ? '🟢' : c.status === 'PAUSED' ? '🟡' : '🔴';
    console.log(`  ${statusIcon} ${c.name}`);
    console.log(`     ID: ${c.id} | ${c.objective} | Budget: ${budget}`);
  }
  console.log();
}

main().catch((err) => {
  console.error('❌ Erreur:', err.message);
  process.exit(1);
});
