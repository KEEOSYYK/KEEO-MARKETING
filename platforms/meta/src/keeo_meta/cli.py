"""CLI keeo-meta — point d'entree Typer."""
from __future__ import annotations

from pathlib import Path

import typer

from .commands import preview as preview_cmd
from .commands import push as push_cmd
from .commands import status as status_cmd

app = typer.Typer(
    name="meta",
    help="Keeo Meta Ads — gestion de campagnes depuis le terminal.",
    no_args_is_help=True,
    add_completion=False,
)


@app.command()
def preview(
    campaign_dir: Path = typer.Argument(
        ...,
        exists=True,
        file_okay=False,
        dir_okay=True,
        help="Dossier de la campagne (ex: campaigns/exemple-campagne)",
    ),
) -> None:
    """Affiche un apercu local d'une campagne (aucun appel API)."""
    preview_cmd.run(campaign_dir)


@app.command()
def push(
    campaign_dir: Path = typer.Argument(
        ...,
        exists=True,
        file_okay=False,
        dir_okay=True,
        help="Dossier de la campagne a pousser vers Meta",
    ),
) -> None:
    """Pousse une campagne vers Meta en statut PAUSED."""
    push_cmd.run(campaign_dir)


@app.command()
def status() -> None:
    """Liste toutes les campagnes du compte publicitaire."""
    status_cmd.run()


if __name__ == "__main__":
    app()
