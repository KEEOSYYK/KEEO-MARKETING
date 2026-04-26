"""Client Meta Marketing API — wrapper autour du SDK facebook-business."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from facebook_business.adobjects.adaccount import AdAccount
from facebook_business.adobjects.advideo import AdVideo
from facebook_business.adobjects.leadgenform import LeadgenForm
from facebook_business.adobjects.page import Page
from facebook_business.adobjects.targetingsearch import TargetingSearch
from facebook_business.api import FacebookAdsApi

load_dotenv()


@dataclass
class MetaConfig:
    app_id: str
    app_secret: str
    access_token: str
    ad_account_id: str
    page_id: str
    instagram_account_id: str | None = None
    pixel_id: str | None = None

    @classmethod
    def from_env(cls) -> "MetaConfig":
        def req(key: str) -> str:
            v = os.environ.get(key)
            if not v:
                raise RuntimeError(
                    f"Variable d'environnement manquante: {key}. "
                    f"Copie platforms/meta/.env.example en .env et renseigne-le."
                )
            return v

        return cls(
            app_id=req("META_APP_ID"),
            app_secret=req("META_APP_SECRET"),
            access_token=req("META_ACCESS_TOKEN"),
            ad_account_id=req("META_AD_ACCOUNT_ID"),
            page_id=req("META_PAGE_ID"),
            instagram_account_id=os.environ.get("META_INSTAGRAM_ACCOUNT_ID"),
            pixel_id=os.environ.get("META_PIXEL_ID"),
        )


def init_api() -> MetaConfig:
    """Initialise le SDK Meta et retourne la config chargee."""
    config = MetaConfig.from_env()
    FacebookAdsApi.init(
        app_id=config.app_id,
        app_secret=config.app_secret,
        access_token=config.access_token,
    )
    return config


def get_account(config: MetaConfig) -> AdAccount:
    return AdAccount(config.ad_account_id)


# ---------------------------------------------------------------------------
# Helpers : upload video, create lead form, search interests
# ---------------------------------------------------------------------------


def upload_video(
    account_id: str,
    access_token: str,
    file_path: Path,
    name: str,
) -> str:
    """Upload une video vers le compte pub et retourne son video_id.

    Utilise le resumable chunked upload Meta (3 phases : start, transfer
    en boucle, finish). Plus robuste qu'un POST monolithique pour les
    gros fichiers ou les connexions instables.

    On contourne le SDK facebook-business 25.0.1 qui plante dans
    `objectparser.parse_single` sur la reponse de `/advideos` (bug
    "string indices must be integers").
    """
    import requests

    file_size = file_path.stat().st_size
    base_url = f"https://graph.facebook.com/v25.0/{account_id}/advideos"

    # ---- Phase 1 : start ------------------------------------------------
    r = requests.post(
        base_url,
        data={
            "access_token": access_token,
            "upload_phase": "start",
            "file_size": file_size,
        },
        timeout=60,
    )
    if not r.ok:
        raise RuntimeError(
            f"Upload video phase=start failed ({r.status_code}): {r.text}"
        )
    start_resp = r.json()
    upload_session_id = start_resp["upload_session_id"]
    video_id = start_resp["video_id"]
    start_offset = int(start_resp["start_offset"])
    end_offset = int(start_resp["end_offset"])

    # ---- Phase 2 : transfer en boucle ----------------------------------
    with open(file_path, "rb") as f:
        while start_offset < end_offset:
            f.seek(start_offset)
            chunk = f.read(end_offset - start_offset)
            r = requests.post(
                base_url,
                data={
                    "access_token": access_token,
                    "upload_phase": "transfer",
                    "upload_session_id": upload_session_id,
                    "start_offset": start_offset,
                },
                files={"video_file_chunk": (file_path.name, chunk)},
                timeout=300,
            )
            if not r.ok:
                raise RuntimeError(
                    f"Upload video phase=transfer failed at offset "
                    f"{start_offset} ({r.status_code}): {r.text}"
                )
            chunk_resp = r.json()
            start_offset = int(chunk_resp["start_offset"])
            end_offset = int(chunk_resp["end_offset"])

    # ---- Phase 3 : finish ----------------------------------------------
    r = requests.post(
        base_url,
        data={
            "access_token": access_token,
            "upload_phase": "finish",
            "upload_session_id": upload_session_id,
            "title": name,
        },
        timeout=60,
    )
    if not r.ok:
        raise RuntimeError(
            f"Upload video phase=finish failed ({r.status_code}): {r.text}"
        )
    if not r.json().get("success"):
        raise RuntimeError(f"Upload video phase=finish: success=false ({r.text})")

    return video_id


def wait_for_video_ready(
    video_id: str, access_token: str, timeout_s: int = 180
) -> None:
    """Poll /{video_id}?fields=status jusqu'a ce que la video soit 'ready'.

    Meta process la video en asynchrone apres l'upload. Tant qu'elle n'est
    pas ready, on ne peut pas recuperer de thumbnails, ni l'utiliser dans
    un AdCreative.
    """
    import time

    import requests

    deadline = time.time() + timeout_s
    last_status = None
    while time.time() < deadline:
        r = requests.get(
            f"https://graph.facebook.com/v25.0/{video_id}",
            params={"access_token": access_token, "fields": "status"},
            timeout=30,
        )
        if not r.ok:
            raise RuntimeError(
                f"Impossible de lire status video {video_id}: {r.text}"
            )
        body = r.json()
        status = body.get("status", {}).get("video_status")
        last_status = status
        if status == "ready":
            return
        if status == "error":
            raise RuntimeError(f"Video {video_id} en erreur: {body}")
        time.sleep(3)
    raise RuntimeError(
        f"Video {video_id} pas ready apres {timeout_s}s (dernier status: {last_status})"
    )


def get_video_thumbnail_url(video_id: str, access_token: str) -> str | None:
    """Retourne l'URL de la thumbnail auto-generee preferee d'une video.

    Les thumbnails sont disponibles des que la video est 'ready'.
    Retourne None si aucune thumbnail n'est disponible.
    """
    import requests

    r = requests.get(
        f"https://graph.facebook.com/v25.0/{video_id}/thumbnails",
        params={"access_token": access_token},
        timeout=30,
    )
    if not r.ok:
        return None
    data = r.json().get("data", [])
    if not data:
        return None
    # Prefere la thumbnail marquee is_preferred si elle existe
    preferred = next((t for t in data if t.get("is_preferred")), None)
    return (preferred or data[0]).get("uri")


# Champs internes (documentation) qui ne doivent jamais etre envoyes a l'API.
_LEAD_FORM_INTERNAL_KEYS = {"notes"}

# Cles dont la valeur doit etre serialisee en JSON string pour l'API Meta.
# Le SDK valide les types (et emet des warnings si on passe des dicts),
# mais l'endpoint /leadgen_forms attend ces champs en JSON string.
_LEAD_FORM_JSON_KEYS = {
    "questions",
    "context_card",
    "thank_you_page",
    "privacy_policy",
    "tracking_parameters",
}


def _prepare_lead_form_params(form_config: dict[str, Any]) -> dict[str, Any]:
    """Prepare les params lead form a envoyer a l'API.

    - Strip les cles internes (notes...)
    - Serialize en JSON string les champs imbriques que l'API attend ainsi
    """
    params: dict[str, Any] = {}
    for key, value in form_config.items():
        if key in _LEAD_FORM_INTERNAL_KEYS:
            continue
        if key in _LEAD_FORM_JSON_KEYS and not isinstance(value, str):
            params[key] = json.dumps(value, ensure_ascii=False)
        else:
            params[key] = value
    return params


def get_page_access_token(user_access_token: str, page_id: str) -> str:
    """Recupere le Page Access Token a partir du User Access Token.

    L'API /leadgen_forms ne marche qu'avec un Page Access Token, pas un
    User Token (meme avec pages_manage_ads accorde).
    """
    import requests

    r = requests.get(
        "https://graph.facebook.com/v25.0/me/accounts",
        params={"access_token": user_access_token, "fields": "id,access_token"},
        timeout=30,
    )
    r.raise_for_status()
    data = r.json().get("data", [])
    for page in data:
        if str(page.get("id")) == str(page_id):
            return page["access_token"]
    raise RuntimeError(
        f"Page {page_id} introuvable dans /me/accounts. "
        f"Verifier que le user a bien les droits sur la page."
    )


def _find_lead_form_by_name(
    page_id: str, name: str, page_access_token: str
) -> str | None:
    """Cherche un Lead Form existant sur la page par son nom exact."""
    import requests

    cursor: str | None = None
    while True:
        params: dict[str, Any] = {
            "access_token": page_access_token,
            "fields": "id,name",
            "limit": 100,
        }
        if cursor:
            params["after"] = cursor
        r = requests.get(
            f"https://graph.facebook.com/v25.0/{page_id}/leadgen_forms",
            params=params,
            timeout=30,
        )
        r.raise_for_status()
        body = r.json()
        for form in body.get("data", []):
            if form.get("name") == name:
                return form["id"]
        cursor = body.get("paging", {}).get("cursors", {}).get("after")
        if not cursor or not body.get("data"):
            return None


def create_lead_form(
    page_id: str,
    form_config: dict[str, Any],
    page_access_token: str,
) -> str:
    """Cree (ou recupere) un Lead Form natif sur la page Facebook.

    Idempotent : si un form avec le meme `name` existe deja, on le
    reutilise (Meta ne permet pas la suppression d'un form). Cela
    permet de relancer un push sans collision.

    IMPORTANT: requiert un Page Access Token (pas le User Token), on
    fait donc l'appel HTTP en direct plutot que via le SDK qui utilise
    le token globalement initialise.
    """
    import requests

    name = form_config.get("name")
    if name:
        existing = _find_lead_form_by_name(page_id, name, page_access_token)
        if existing:
            return existing

    params = _prepare_lead_form_params(form_config)
    params["access_token"] = page_access_token

    r = requests.post(
        f"https://graph.facebook.com/v25.0/{page_id}/leadgen_forms",
        data=params,
        timeout=60,
    )
    if not r.ok:
        raise RuntimeError(
            f"Echec creation Lead Form (status {r.status_code}): {r.text}"
        )
    return r.json()["id"]


def search_interest_ids(interest_names: list[str]) -> list[dict[str, str]]:
    """Resout une liste de noms d'interets vers leurs IDs API.

    Utilise le endpoint targetingsearch. Si un interet n'est pas trouve,
    il est simplement ignore (un warning est print sur stderr).
    """
    import sys

    resolved: list[dict[str, str]] = []
    for name in interest_names:
        try:
            results = TargetingSearch.search(
                params={"type": "adinterest", "q": name, "limit": 1}
            )
            if results and len(results) > 0:
                r = results[0]
                resolved.append({"id": r["id"], "name": r["name"]})
            else:
                print(
                    f"  [!] Interet '{name}' introuvable dans TargetingSearch, ignore.",
                    file=sys.stderr,
                )
        except Exception as e:  # noqa: BLE001
            print(
                f"  [!] Erreur en cherchant l'interet '{name}': {e}",
                file=sys.stderr,
            )
    return resolved


def inject_utms(url: str, campaign_slug: str, adset_slug: str) -> str:
    """Ajoute les parametres UTM standard a une URL."""
    from urllib.parse import urlencode, urlparse, urlunparse, parse_qsl

    parsed = urlparse(url)
    query = dict(parse_qsl(parsed.query))
    query.update(
        {
            "utm_source": "meta",
            "utm_medium": "paid_social",
            "utm_campaign": campaign_slug,
            "utm_content": adset_slug,
        }
    )
    return urlunparse(parsed._replace(query=urlencode(query)))
