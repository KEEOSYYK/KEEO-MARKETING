import 'dotenv/config';

const BASE_URL = 'https://graph.facebook.com/v21.0';

const config = {
  accessToken: process.env.META_ACCESS_TOKEN,
  adAccountId: process.env.META_AD_ACCOUNT_ID,
  pixelId: process.env.META_PIXEL_ID,
  pageId: process.env.META_PAGE_ID,
};

export async function metaApi(endpoint, method = 'GET', body = null) {
  const url = new URL(`${BASE_URL}/${endpoint}`);
  if (method === 'GET') {
    url.searchParams.set('access_token', config.accessToken);
  }

  const options = { method, headers: {} };

  if (body && method === 'POST') {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify({ ...body, access_token: config.accessToken });
  }

  const res = await fetch(url, options);
  const data = await res.json();

  if (!res.ok) {
    const err = data.error || data;
    throw new Error(`Meta API ${res.status}: ${err.message || JSON.stringify(err)}`);
  }

  return data;
}

export async function createCampaign(params) {
  return metaApi(`${config.adAccountId}/campaigns`, 'POST', params);
}

export async function createAdSet(campaignId, params) {
  return metaApi(`${config.adAccountId}/adsets`, 'POST', {
    ...params,
    campaign_id: campaignId,
  });
}

export async function createAdCreative(params) {
  return metaApi(`${config.adAccountId}/adcreatives`, 'POST', params);
}

export async function createAd(adSetId, creativeId, params) {
  return metaApi(`${config.adAccountId}/ads`, 'POST', {
    ...params,
    adset_id: adSetId,
    creative: { creative_id: creativeId },
  });
}

export async function getCampaigns() {
  return metaApi(
    `${config.adAccountId}/campaigns?fields=id,name,status,objective,daily_budget,lifetime_budget`
  );
}

export { config };
