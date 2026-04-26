"""Chargement des configs de campagne depuis les fichiers JSON."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class CampaignBundle:
    """Represente une campagne complete : campagne + adsets + ads + lead form optionnel."""

    root: Path
    campaign: dict[str, Any]
    adsets: dict[str, dict[str, Any]]
    ads: list[dict[str, Any]]
    lead_form: dict[str, Any] | None = None
    meta_root: Path = field(default_factory=Path)


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _find_meta_root(campaign_dir: Path) -> Path:
    """Remonte depuis le dossier campagne jusqu'a platforms/meta/.

    Attendu : .../platforms/meta/campaigns/<nom-campagne>/
    Donc meta_root = campaign_dir.parent.parent (parent de 'campaigns/').
    """
    current = campaign_dir.resolve()
    for parent in [current.parent, current.parent.parent]:
        if parent.name == "meta" and parent.parent.name == "platforms":
            return parent
    # Fallback : parent du dossier 'campaigns/'
    return current.parent.parent


def load_campaign(campaign_dir: Path) -> CampaignBundle:
    """Charge la config complete d'une campagne depuis son dossier."""
    campaign_dir = Path(campaign_dir).resolve()
    if not campaign_dir.is_dir():
        raise FileNotFoundError(f"Dossier campagne introuvable: {campaign_dir}")

    campaign_file = campaign_dir / "campaign.json"
    if not campaign_file.exists():
        raise FileNotFoundError(f"campaign.json manquant dans {campaign_dir}")

    campaign = load_json(campaign_file)

    # Lead Form (optionnel)
    lead_form: dict[str, Any] | None = None
    lead_form_file = campaign_dir / "lead_form.json"
    if lead_form_file.exists():
        lead_form = load_json(lead_form_file)

    adsets: dict[str, dict[str, Any]] = {}
    adsets_dir = campaign_dir / "adsets"
    if adsets_dir.is_dir():
        for f in sorted(adsets_dir.glob("*.json")):
            adsets[f.stem] = load_json(f)

    ads: list[dict[str, Any]] = []
    ads_dir = campaign_dir / "ads"
    if ads_dir.is_dir():
        for f in sorted(ads_dir.glob("*.json")):
            ads.append(load_json(f))

    return CampaignBundle(
        root=campaign_dir,
        campaign=campaign,
        adsets=adsets,
        ads=ads,
        lead_form=lead_form,
        meta_root=_find_meta_root(campaign_dir),
    )


def resolve_media_path(meta_root: Path, relative_path: str) -> Path:
    """Resout un chemin media relatif a platforms/meta/."""
    p = (meta_root / relative_path).resolve()
    if not p.exists():
        raise FileNotFoundError(
            f"Media introuvable: {p}\n"
            f"  meta_root = {meta_root}\n"
            f"  chemin relatif = {relative_path}"
        )
    return p
