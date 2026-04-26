"""Push d'une campagne vers Meta en statut PAUSED.

Flow :
1. Charger le bundle (campagne + adsets + ads + lead_form optionnel)
2. Init SDK
3. Creer le Lead Form si present (sur la Page FB)
4. Upload des videos (une seule fois par chemin unique)
5. Creer la campagne en PAUSED (CBO ou ABO selon presence de daily_budget)
6. Creer les adsets (targeting, interests resolus, promoted_object pixel+LEAD,
   destination_type=ON_AD si Lead Form)
7. Creer les creatives + ads (un ad par (creative x adset) — support array 'adsets')
8. Recap final
"""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from facebook_business.adobjects.ad import Ad
from facebook_business.adobjects.adcreative import AdCreative
from facebook_business.adobjects.adset import AdSet
from facebook_business.adobjects.campaign import Campaign
from rich.console import Console

from ..api import (
    create_lead_form,
    get_account,
    get_page_access_token,
    get_video_thumbnail_url,
    init_api,
    inject_utms,
    search_interest_ids,
    upload_video,
    wait_for_video_ready,
)
from ..config import CampaignBundle, load_campaign, resolve_media_path

console = Console()


def _slugify(name: str) -> str:
    """Simple slugify pour les UTM."""
    import re

    s = name.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def _strip_meta_keys(d: dict[str, Any]) -> dict[str, Any]:
    """Supprime les cles de documentation qui ne sont pas envoyees a l'API."""
    return {k: v for k, v in d.items() if k != "notes"}


def _resolve_targeting(targeting: dict[str, Any]) -> dict[str, Any]:
    """Convertit les interets en strings vers des objets {id, name}
    via TargetingSearch. Les autres champs passent tels quels."""
    if not targeting:
        return targeting

    targeting = copy.deepcopy(targeting)
    flexible_spec = targeting.get("flexible_spec")
    if not flexible_spec:
        return targeting

    for spec in flexible_spec:
        interests = spec.get("interests")
        if not interests:
            continue
        # Si les interets sont deja des dicts {id, name}, on laisse tel quel
        if all(isinstance(i, dict) for i in interests):
            continue
        # Sinon on resout les strings
        string_interests = [i for i in interests if isinstance(i, str)]
        if string_interests:
            console.print(
                f"    [dim]Resolution des interets: {', '.join(string_interests)}[/dim]"
            )
            resolved = search_interest_ids(string_interests)
            spec["interests"] = resolved

    return targeting


def _upload_all_videos(
    account_id: str, access_token: str, bundle: CampaignBundle
) -> dict[str, dict[str, str]]:
    """Upload les videos referencees par les ads. Retourne un mapping
    {chemin_relatif: {"video_id": ..., "thumbnail_url": ...}}
    pour deduplication (une meme video referencee par plusieurs ads
    n'est uploadee qu'une fois).

    Apres l'upload, on attend que Meta process la video ('ready') puis
    on recupere l'URL de thumbnail auto-generee (obligatoire pour les
    AdCreatives video).
    """
    uploaded: dict[str, dict[str, str]] = {}

    for ad_cfg in bundle.ads:
        creative = ad_cfg.get("creative", {})
        media = creative.get("media", {})
        if media.get("type") != "VIDEO":
            continue

        rel_path = media.get("path")
        if not rel_path or rel_path in uploaded:
            continue

        abs_path = resolve_media_path(bundle.meta_root, rel_path)
        size_mb = abs_path.stat().st_size / (1024 * 1024)
        console.print(
            f"  [cyan]Upload video[/cyan] {abs_path.name} "
            f"([dim]{size_mb:.1f} Mo[/dim])..."
        )
        video_id = upload_video(
            account_id, access_token, abs_path, name=ad_cfg["name"]
        )
        console.print(f"    [green]OK[/green] video_id = {video_id}")

        console.print("    [dim]Attente du processing Meta (ready)...[/dim]")
        wait_for_video_ready(video_id, access_token, timeout_s=180)
        thumb_url = get_video_thumbnail_url(video_id, access_token)
        if not thumb_url:
            raise RuntimeError(
                f"Aucune thumbnail generee pour la video {video_id}"
            )
        console.print("    [green]OK[/green] thumbnail recuperee")

        uploaded[rel_path] = {"video_id": video_id, "thumbnail_url": thumb_url}

    return uploaded


def _build_adset_params(
    adset_cfg: dict[str, Any],
    campaign_id: str,
    page_id: str,
    pixel_id: str | None,
    has_lead_form: bool,
) -> dict[str, Any]:
    """Prepare les params a envoyer a create_ad_set."""
    params = _strip_meta_keys(adset_cfg)
    params["campaign_id"] = campaign_id
    params.setdefault("status", "PAUSED")

    # Targeting : resoudre les interets par nom
    if "targeting" in params:
        params["targeting"] = _resolve_targeting(params["targeting"])

    # promoted_object : obligatoire pour LEAD_GENERATION
    # - Lead Form natif (ON_AD) : promoted_object = page_id
    # - Conversions web via pixel : promoted_object = pixel_id + LEAD
    if params.get("optimization_goal") in (
        "LEAD_GENERATION",
        "OFFSITE_CONVERSIONS",
    ):
        if has_lead_form:
            params["promoted_object"] = {"page_id": page_id}
        elif pixel_id:
            params["promoted_object"] = {
                "pixel_id": pixel_id,
                "custom_event_type": "LEAD",
            }

    return params


def _build_creative_params(
    ad_cfg: dict[str, Any],
    page_id: str,
    instagram_account_id: str | None,
    video_id: str | None,
    thumbnail_url: str | None,
    lead_form_id: str | None,
    thank_you_url: str,
) -> dict[str, Any]:
    """Construit les params du AdCreative (video + lead form)."""
    creative_cfg = ad_cfg["creative"]

    call_to_action = {
        "type": creative_cfg.get("call_to_action", "LEARN_MORE"),
        "value": {
            "link": thank_you_url,
        },
    }
    if lead_form_id:
        call_to_action["value"]["lead_gen_form_id"] = lead_form_id

    if video_id:
        # Ad video : il faut une thumbnail (image_url ou image_hash)
        video_data: dict[str, Any] = {
            "video_id": video_id,
            "title": creative_cfg.get("title", ""),
            "message": creative_cfg.get("body", ""),
            "link_description": creative_cfg.get("link_description", ""),
            "call_to_action": call_to_action,
        }
        if thumbnail_url:
            video_data["image_url"] = thumbnail_url
        story_spec: dict[str, Any] = {
            "page_id": page_id,
            "video_data": video_data,
        }
    else:
        # Lien (fallback)
        story_spec = {
            "page_id": page_id,
            "link_data": {
                "name": creative_cfg.get("title", ""),
                "message": creative_cfg.get("body", ""),
                "link": thank_you_url,
                "call_to_action": call_to_action,
            },
        }

    if instagram_account_id:
        # Meta v25+ : `instagram_actor_id` deprecated -> `instagram_user_id`
        story_spec["instagram_user_id"] = instagram_account_id

    return {
        "name": f"Creative — {ad_cfg['name']}",
        "object_story_spec": story_spec,
    }


def run(campaign_dir: Path) -> None:
    bundle = load_campaign(campaign_dir)
    config = init_api()
    account = get_account(config)

    campaign_slug = _slugify(bundle.campaign["name"])

    console.print(f"\n[bold cyan]>> Campagne:[/bold cyan] {bundle.campaign['name']}")

    # ---- 1. Lead Form (optionnel) --------------------------------------
    lead_form_id: str | None = None
    if bundle.lead_form:
        console.print("\n[cyan]1. Lead Form[/cyan]")
        page_token = get_page_access_token(config.access_token, config.page_id)
        lead_form_id = create_lead_form(
            config.page_id, bundle.lead_form, page_token
        )
        console.print(f"  [green]OK[/green] Lead Form cree — ID: {lead_form_id}")

    # ---- 2. Upload videos ---------------------------------------------
    console.print("\n[cyan]2. Upload media[/cyan]")
    uploaded_videos = _upload_all_videos(
        config.ad_account_id, config.access_token, bundle
    )
    if not uploaded_videos:
        console.print("  [dim]Aucune video a uploader.[/dim]")

    # ---- 3. Campagne ---------------------------------------------------
    console.print("\n[cyan]3. Campagne[/cyan]")
    campaign_params = _strip_meta_keys(bundle.campaign)
    campaign_params.setdefault("status", "PAUSED")
    campaign = account.create_campaign(
        params=campaign_params,
        fields=[Campaign.Field.id, Campaign.Field.name],
    )
    campaign_id = campaign["id"]
    console.print(f"  [green]OK[/green] Campagne creee — ID: {campaign_id}")

    # ---- 4. AdSets -----------------------------------------------------
    console.print("\n[cyan]4. AdSets[/cyan]")
    adset_ids: dict[str, str] = {}
    has_lead_form = lead_form_id is not None
    for key, adset_cfg in bundle.adsets.items():
        console.print(f"\n  [bold]{adset_cfg['name']}[/bold] [dim]({key})[/dim]")
        params = _build_adset_params(
            adset_cfg,
            campaign_id=campaign_id,
            page_id=config.page_id,
            pixel_id=config.pixel_id,
            has_lead_form=has_lead_form,
        )
        adset = account.create_ad_set(
            params=params,
            fields=[AdSet.Field.id],
        )
        adset_ids[key] = adset["id"]
        console.print(f"    [green]OK[/green] AdSet cree — ID: {adset['id']}")

    # ---- 5. Ads (un ad par adset x creative) ---------------------------
    console.print("\n[cyan]5. Ads[/cyan]")
    created_ads: list[dict[str, str]] = []
    for ad_cfg in bundle.ads:
        # Support old schema (adset: string) et new schema (adsets: list)
        adset_keys: list[str]
        if "adsets" in ad_cfg:
            adset_keys = ad_cfg["adsets"]
        elif "adset" in ad_cfg:
            adset_keys = [ad_cfg["adset"]]
        else:
            console.print(
                f"  [red]X[/red] Ad '{ad_cfg['name']}' n'a pas de champ 'adset' ou 'adsets', ignoree."
            )
            continue

        # video_id + thumbnail (commun a tous les duplicatas de cette ad)
        media = ad_cfg.get("creative", {}).get("media", {})
        video_id: str | None = None
        thumbnail_url: str | None = None
        if media.get("type") == "VIDEO":
            video_info = uploaded_videos.get(media.get("path", ""))
            if video_info:
                video_id = video_info["video_id"]
                thumbnail_url = video_info["thumbnail_url"]

        for adset_key in adset_keys:
            adset_id = adset_ids.get(adset_key)
            if not adset_id:
                console.print(
                    f"  [red]X[/red] AdSet '{adset_key}' introuvable pour "
                    f"ad '{ad_cfg['name']}', ignoree."
                )
                continue

            adset_slug = _slugify(bundle.adsets[adset_key]["name"])
            thank_you_url = inject_utms(
                ad_cfg["creative"].get("link_url", "https://www.keeolaser.fr/"),
                campaign_slug,
                adset_slug,
            )

            console.print(
                f"\n  [bold]{ad_cfg['name']}[/bold] "
                f"[dim]-> adset {adset_key}[/dim]"
            )

            creative_params = _build_creative_params(
                ad_cfg,
                page_id=config.page_id,
                instagram_account_id=config.instagram_account_id,
                video_id=video_id,
                thumbnail_url=thumbnail_url,
                lead_form_id=lead_form_id,
                thank_you_url=thank_you_url,
            )

            creative = account.create_ad_creative(
                params=creative_params,
                fields=[AdCreative.Field.id],
            )
            console.print(f"    [green]OK[/green] Creative cree — ID: {creative['id']}")

            ad_name = (
                f"{ad_cfg['name']} [{adset_key}]"
                if len(adset_keys) > 1
                else ad_cfg["name"]
            )
            ad = account.create_ad(
                params={
                    "name": ad_name,
                    "status": ad_cfg.get("status", "PAUSED"),
                    "adset_id": adset_id,
                    "creative": {"creative_id": creative["id"]},
                },
                fields=[Ad.Field.id],
            )
            console.print(f"    [green]OK[/green] Ad creee — ID: {ad['id']}")
            created_ads.append({"id": ad["id"], "name": ad_name, "adset": adset_key})

    # ---- 6. Recap -------------------------------------------------------
    console.print("\n[bold green]" + "=" * 60 + "[/bold green]")
    console.print("[bold green]Push termine — campagne en PAUSED dans Ads Manager[/bold green]")
    console.print("[bold green]" + "=" * 60 + "[/bold green]")
    console.print(f"\n  Campagne       : [cyan]{campaign_id}[/cyan]")
    if lead_form_id:
        console.print(f"  Lead Form      : [cyan]{lead_form_id}[/cyan]")
    console.print(f"  AdSets         : {len(adset_ids)}")
    console.print(f"  Ads creees     : {len(created_ads)}")
    console.print(
        f"\n  Ouvre Ads Manager : "
        f"[blue]https://adsmanager.facebook.com/adsmanager/manage/campaigns"
        f"?act={config.ad_account_id.replace('act_', '')}"
        f"&selected_campaign_ids={campaign_id}[/blue]\n"
    )
