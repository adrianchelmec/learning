"""CLI entry-point for the Spring Boot YAML config merger."""

import sys
from pathlib import Path

import click
import yaml

from .loader import ConfigLoader


@click.group()
def main() -> None:
    """Merge Spring Boot YAML configs by tenant, environment, and datacenter."""


@main.command("merge")
@click.argument("root", type=click.Path(exists=True, file_okay=False))
@click.argument("tenant")
@click.argument("env")
@click.argument("datacenter")
@click.option(
    "--output", "-o",
    type=click.Path(dir_okay=False, writable=True),
    default=None,
    help="Write merged YAML to this file instead of stdout.",
)
@click.option(
    "--show-sources", is_flag=True, default=False,
    help="Print the source files that were merged (to stderr).",
)
def merge_cmd(
    root: str,
    tenant: str,
    env: str,
    datacenter: str,
    output: str | None,
    show_sources: bool,
) -> None:
    """Merge configs for TENANT / ENV / DATACENTER under ROOT directory.

    Example:\n
        yaml-merger merge ./configs my-tenant production us-east-1
    """
    loader = ConfigLoader(root)
    merged, sources = loader.merge_with_sources(tenant, env, datacenter)

    if show_sources:
        for src in sources:
            click.echo(f"  [source] {src}", err=True)
        if not sources:
            click.echo("  [warn] No config files found.", err=True)

    dumped = yaml.dump(merged, default_flow_style=False, sort_keys=False, allow_unicode=True)

    if output:
        Path(output).write_text(dumped, encoding="utf-8")
        click.echo(f"Written to {output}", err=True)
    else:
        click.echo(dumped, nl=False)


@main.command("list")
@click.argument("root", type=click.Path(exists=True, file_okay=False))
@click.option("--tenant", "-t", default=None, help="Filter to a specific tenant.")
@click.option("--env", "-e", default=None, help="Filter to a specific environment.")
def list_cmd(root: str, tenant: str | None, env: str | None) -> None:
    """List available tenants, environments, or datacenters under ROOT."""
    loader = ConfigLoader(root)

    if tenant and env:
        items = loader.list_datacenters(tenant, env)
        label = f"Datacenters for {tenant}/{env}"
    elif tenant:
        items = loader.list_envs(tenant)
        label = f"Environments for tenant '{tenant}'"
    else:
        items = loader.list_tenants()
        label = "Tenants"

    click.echo(f"{label}:")
    for item in items:
        click.echo(f"  {item}")
    if not items:
        click.echo("  (none found)")
