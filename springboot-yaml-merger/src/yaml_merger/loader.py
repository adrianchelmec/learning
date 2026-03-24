"""
Config discovery and loading for Spring Boot YAML files.

Expected directory layout (all files are optional):

    <root>/
        application.yml                          # global defaults
        <tenant>/
            application.yml                      # tenant-level overrides
            <env>/
                application.yml                  # env-level overrides
                <datacenter>/
                    application.yml              # datacenter-level overrides

The loader resolves configs in priority order (lowest → highest):
    global → tenant → env → datacenter
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator

import yaml

from .merger import merge_layers

_CONFIG_FILENAME = "application.yml"


def _load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return data or {}


class ConfigLoader:
    """Discover and merge Spring Boot YAML configs from a root directory."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        if not self.root.is_dir():
            raise ValueError(f"Root directory does not exist: {self.root}")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def merge(
        self,
        tenant: str,
        env: str,
        datacenter: str,
    ) -> dict:
        """Return the fully merged config for the given tenant/env/datacenter."""
        layers = list(self._resolve_layers(tenant, env, datacenter))
        return merge_layers([data for _, data in layers])

    def merge_with_sources(
        self,
        tenant: str,
        env: str,
        datacenter: str,
    ) -> tuple[dict, list[Path]]:
        """Like :meth:`merge` but also returns the list of source files used."""
        layers = list(self._resolve_layers(tenant, env, datacenter))
        merged = merge_layers([data for _, data in layers])
        sources = [path for path, _ in layers]
        return merged, sources

    def list_tenants(self) -> list[str]:
        return self._subdirs(self.root)

    def list_envs(self, tenant: str) -> list[str]:
        return self._subdirs(self.root / tenant)

    def list_datacenters(self, tenant: str, env: str) -> list[str]:
        return self._subdirs(self.root / tenant / env)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _resolve_layers(
        self,
        tenant: str,
        env: str,
        datacenter: str,
    ) -> Iterator[tuple[Path, dict]]:
        candidates = [
            self.root / _CONFIG_FILENAME,
            self.root / tenant / _CONFIG_FILENAME,
            self.root / tenant / env / _CONFIG_FILENAME,
            self.root / tenant / env / datacenter / _CONFIG_FILENAME,
        ]
        for path in candidates:
            if path.is_file():
                yield path, _load_yaml(path)

    @staticmethod
    def _subdirs(path: Path) -> list[str]:
        if not path.is_dir():
            return []
        return sorted(
            entry.name
            for entry in path.iterdir()
            if entry.is_dir() and not entry.name.startswith(".")
        )
