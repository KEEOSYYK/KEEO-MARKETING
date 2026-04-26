"""Apercu local d'une campagne — aucun appel API."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ..config import load_campaign, resolve_media_path

console = Console()


def _fmt_budget(cents: int | None) -> str:
    if cents is None:
        return "—"
    return f"{int(cents) / 100:.2f}€/jour"


def _fmt_geo(targeting: dict[str, Any]) -> str:
    geo = targeting.get("geo_locations", {})
    parts: list[str] = []

    countries = geo.get("countries")
    if countries:
        parts.append(f"Pays: {', '.join(countries)}")

    custom = geo.get("custom_locations")
    if custom:
        for loc in custom:
            addr = loc.get("address_string", f"{loc.get('latitude')},{loc.get('longitude')}")
            radius = loc.get("radius")
            unit = loc.get("distance_unit", "km")
            parts.append(f"Rayon {radius}{unit[:2]} autour de {addr}")

    cities = geo.get("cities")
    if cities:
        city_names = [c.get("name", "?") for c in cities]
        parts.append(f"Villes: {', '.join(city_names)}")

    return " | ".join(parts) if parts else "—"


def _fmt_interests(targeting: dict[str, Any]) -> str:
    flex = targeting.get("flexible_spec", [])
    if not flex:
        return "—"
    all_interests: list[str] = []
    for spec in flex:
        interests = spec.get("interests", [])
        for i in interests:
            if isinstance(i, dict):
                all_interests.append(i.get("name", i.get("id", "?")))
            else:
                all_interests.append(str(i))
    return ", ".join(all_interests) if all_interests else "—"


def _is_advantage(targeting: dict[str, Any]) -> bool:
    auto = targeting.get("targeting_automation", {})
    return auto.get("advantage_audience") == 1


def run(campaign_dir: Path) -> None:
    bundle = load_campaign(campaign_dir)
    campaign = bundle.campaign

    # ---- Campagne ------------------------------------------------------
    cbo = "daily_budget" in campaign
    budget_line = (
        f"Budget: [green]{_fmt_budget(campaign.get('daily_budget'))}[/green] [dim](CBO)[/dim]"
        if cbo
        else "Budget: [dim](ABO — defini au niveau adset)[/dim]"
    )
    console.print(
        Panel.fit(
            f"[bold]{campaign['name']}[/bold]\n"
            f"Objectif: [cyan]{campaign['objective']}[/cyan]\n"
            f"{budget_line}\n"
            f"Statut: [yellow]{campaign['status']}[/yellow]\n"
            f"Strategie: {campaign.get('bid_strategy', 'N/A')}",
            title="CAMPAGNE",
            border_style="cyan",
        )
    )

    # ---- Lead Form ----------------------------------------------------
    if bundle.lead_form:
        lf = bundle.lead_form
        questions = lf.get("questions", [])
        thank = lf.get("thank_you_page", {})
        privacy = lf.get("privacy_policy", {})
        console.print(
            Panel.fit(
                f"[bold]{lf.get('name', '—')}[/bold]\n"
                f"Locale: {lf.get('locale', 'FR')}\n"
                f"Questions: [cyan]{len(questions)}[/cyan] "
                f"([dim]{', '.join(q.get('type', '?') for q in questions)}[/dim])\n"
                f"Politique: [blue]{privacy.get('url', '—')}[/blue]\n"
                f"Thank you: \"{thank.get('title', '—')}\" "
                f"-> [blue]{thank.get('website_url', '—')}[/blue]",
                title="LEAD FORM (Instant Form)",
                border_style="magenta",
            )
        )

    # ---- AdSets --------------------------------------------------------
    if bundle.adsets:
        table = Table(title="AdSets", show_lines=True)
        table.add_column("Nom", style="bold")
        table.add_column("Budget")
        table.add_column("Opti")
        table.add_column("Audience")
        table.add_column("Age / Genre")
        table.add_column("Placements")

        for key, adset in bundle.adsets.items():
            targeting = adset.get("targeting", {})
            adset_budget = (
                _fmt_budget(adset.get("daily_budget"))
                if "daily_budget" in adset
                else "[dim](CBO)[/dim]"
            )

            audience_lines: list[str] = []
            if _is_advantage(targeting):
                audience_lines.append("[magenta]Advantage+ Audience[/magenta]")
            audience_lines.append(_fmt_geo(targeting))
            interests_str = _fmt_interests(targeting)
            if interests_str != "—":
                audience_lines.append(f"[dim]Interets:[/dim] {interests_str}")

            age_min = targeting.get("age_min", "?")
            age_max = targeting.get("age_max", "?")
            genders = targeting.get("genders", [0])
            gender_map = {0: "Tous", 1: "Hommes", 2: "Femmes"}
            gender_str = "/".join(gender_map.get(g, str(g)) for g in genders)

            platforms = ", ".join(targeting.get("publisher_platforms", []))

            table.add_row(
                f"{adset['name']}\n[dim]({key})[/dim]",
                adset_budget,
                adset.get("optimization_goal", "—"),
                "\n".join(audience_lines),
                f"{age_min}-{age_max}\n{gender_str}",
                platforms,
            )
        console.print(table)

    # ---- Ads ----------------------------------------------------------
    if bundle.ads:
        table = Table(title="Ads", show_lines=True)
        table.add_column("Nom", style="bold")
        table.add_column("AdSets cibles")
        table.add_column("Titre")
        table.add_column("CTA")
        table.add_column("Media")

        for ad in bundle.ads:
            creative = ad.get("creative", {})
            media = creative.get("media", {})

            # Support old (adset string) et new (adsets list)
            if "adsets" in ad:
                adsets_str = ", ".join(ad["adsets"])
            elif "adset" in ad:
                adsets_str = ad["adset"]
            else:
                adsets_str = "—"

            # Verifier que la video existe
            media_line = f"{media.get('type', '?')} — {media.get('path', '—')}"
            rel_path = media.get("path")
            if rel_path:
                try:
                    abs_path = resolve_media_path(bundle.meta_root, rel_path)
                    size_mb = abs_path.stat().st_size / (1024 * 1024)
                    media_line += f"\n[green]OK[/green] [dim]{size_mb:.1f} Mo[/dim]"
                except FileNotFoundError:
                    media_line += "\n[red]X MANQUANT[/red]"

            table.add_row(
                ad["name"],
                adsets_str,
                creative.get("title", "—"),
                creative.get("call_to_action", "—"),
                media_line,
            )
        console.print(table)

        # Texte principal de chaque ad en dessous du tableau
        for ad in bundle.ads:
            body = ad.get("creative", {}).get("body", "")
            if body:
                console.print(
                    Panel(
                        body,
                        title=f"Texte principal — {ad['name']}",
                        border_style="dim",
                        padding=(0, 1),
                    )
                )
