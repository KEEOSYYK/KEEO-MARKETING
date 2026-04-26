"""Liste les campagnes du compte publicitaire."""
from __future__ import annotations

from facebook_business.adobjects.campaign import Campaign
from rich.console import Console
from rich.table import Table

from ..api import get_account, init_api

console = Console()

STATUS_ICONS = {
    "ACTIVE": "[green]ON[/green]",
    "PAUSED": "[yellow]PAUSE[/yellow]",
    "DELETED": "[red]DEL[/red]",
    "ARCHIVED": "[dim]ARCH[/dim]",
}


def run() -> None:
    config = init_api()
    account = get_account(config)

    campaigns = list(
        account.get_campaigns(
            fields=[
                Campaign.Field.id,
                Campaign.Field.name,
                Campaign.Field.status,
                Campaign.Field.objective,
                Campaign.Field.daily_budget,
                Campaign.Field.lifetime_budget,
            ]
        )
    )

    if not campaigns:
        console.print("[yellow]Aucune campagne trouvee sur ce compte.[/yellow]")
        return

    table = Table(title=f"Campagnes — {config.ad_account_id}")
    table.add_column("Statut")
    table.add_column("Nom")
    table.add_column("ID", style="dim")
    table.add_column("Objectif")
    table.add_column("Budget")

    for c in campaigns:
        status = c.get("status", "")
        icon = STATUS_ICONS.get(status, status)

        daily = c.get("daily_budget")
        lifetime = c.get("lifetime_budget")
        if daily:
            budget = f"{int(daily) / 100:.2f}€/jour"
        elif lifetime:
            budget = f"{int(lifetime) / 100:.2f}€ lifetime"
        else:
            budget = "—"

        table.add_row(
            icon,
            c.get("name", "—"),
            c.get("id", "—"),
            c.get("objective", "—"),
            budget,
        )

    console.print(table)
