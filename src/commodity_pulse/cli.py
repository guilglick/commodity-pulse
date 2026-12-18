"""Command-line entry point: ``uv run commodity-pulse --help``."""

import logging
from datetime import date
from typing import Annotated

import typer

from commodity_pulse import pipeline
from commodity_pulse.quality import DataQualityError
from commodity_pulse.settings import get_settings

app = typer.Typer(no_args_is_help=True, help="France seaborne raw-material import monitor.")


@app.callback()
def _setup(verbose: Annotated[bool, typer.Option("--verbose", "-v")] = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # httpx logs every request at INFO; keep that noise for --verbose only
    logging.getLogger("httpx").setLevel(logging.INFO if verbose else logging.WARNING)


@app.command()
def refresh(
    source: pipeline.Source = pipeline.Source.ALL,
    full: Annotated[bool, typer.Option(help="Re-download the full history.")] = False,
) -> None:
    """Fetch new data from the APIs into the silver layer (non-zero exit if a source failed)."""
    try:
        pipeline.refresh(get_settings(), source, full)
    except pipeline.RefreshError as exc:
        typer.secho(f"{exc.message} (tracebacks logged above)", fg="red", err=True)
        raise typer.Exit(1) from exc


@app.command()
def check() -> None:
    """Run data-quality checks on the silver layer (non-zero exit on failure)."""
    try:
        pipeline.check(get_settings(), date.today())
    except DataQualityError as exc:
        typer.secho(f"Data-quality checks failed:\n{exc}", fg="red", err=True)
        raise typer.Exit(1) from exc


@app.command()
def marts() -> None:
    """Build the gold tables consumed by the dashboard."""
    pipeline.build_marts(get_settings(), date.today())


@app.command()
def run(full: bool = False) -> None:
    """Refresh → check → marts, as the daily job does."""
    refresh(pipeline.Source.ALL, full)
    check()
    marts()
