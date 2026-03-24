"""Tests for deep_merge and ConfigLoader."""

from pathlib import Path

import pytest

from yaml_merger.merger import deep_merge, merge_layers
from yaml_merger.loader import ConfigLoader

FIXTURES = Path(__file__).parent / "fixtures" / "configs"


# ---------------------------------------------------------------------------
# deep_merge unit tests
# ---------------------------------------------------------------------------

class TestDeepMerge:
    def test_scalar_override(self):
        result = deep_merge({"a": 1}, {"a": 2})
        assert result == {"a": 2}

    def test_new_key_added(self):
        result = deep_merge({"a": 1}, {"b": 2})
        assert result == {"a": 1, "b": 2}

    def test_nested_dict_merged(self):
        base = {"spring": {"datasource": {"url": "old", "pool": 5}}}
        override = {"spring": {"datasource": {"url": "new"}}}
        result = deep_merge(base, override)
        assert result["spring"]["datasource"]["url"] == "new"
        assert result["spring"]["datasource"]["pool"] == 5

    def test_list_unique_merge(self):
        base = {"items": ["a", "b", "c"]}
        override = {"items": ["b", "d"]}
        result = deep_merge(base, override)
        assert result["items"] == ["a", "b", "c", "d"]

    def test_list_no_duplicates(self):
        base = {"items": ["x", "y"]}
        override = {"items": ["x", "y"]}
        result = deep_merge(base, override)
        assert result["items"] == ["x", "y"]

    def test_base_unchanged(self):
        base = {"a": {"b": 1}}
        override = {"a": {"c": 2}}
        result = deep_merge(base, override)
        assert base == {"a": {"b": 1}}   # original not mutated
        assert result == {"a": {"b": 1, "c": 2}}

    def test_empty_base(self):
        assert deep_merge({}, {"a": 1}) == {"a": 1}

    def test_empty_override(self):
        assert deep_merge({"a": 1}, {}) == {"a": 1}

    def test_scalar_over_dict_wins(self):
        # override replaces the dict with a scalar
        result = deep_merge({"a": {"b": 1}}, {"a": "flat"})
        assert result["a"] == "flat"


class TestMergeLayers:
    def test_empty_layers(self):
        assert merge_layers([]) == {}

    def test_single_layer(self):
        assert merge_layers([{"a": 1}]) == {"a": 1}

    def test_priority_order(self):
        layers = [{"a": 1, "b": 10}, {"a": 2}, {"a": 3}]
        result = merge_layers(layers)
        assert result["a"] == 3
        assert result["b"] == 10


# ---------------------------------------------------------------------------
# ConfigLoader integration tests
# ---------------------------------------------------------------------------

class TestConfigLoader:
    def test_invalid_root_raises(self):
        with pytest.raises(ValueError):
            ConfigLoader("/nonexistent/path")

    def test_list_tenants(self):
        loader = ConfigLoader(FIXTURES)
        tenants = loader.list_tenants()
        assert "tenant-a" in tenants
        assert "tenant-b" in tenants

    def test_list_envs(self):
        loader = ConfigLoader(FIXTURES)
        envs = loader.list_envs("tenant-a")
        assert "dev" in envs
        assert "prod" in envs

    def test_list_datacenters(self):
        loader = ConfigLoader(FIXTURES)
        dcs = loader.list_datacenters("tenant-a", "dev")
        assert "dc1" in dcs

    def test_merge_global_only(self):
        """When no tenant/env/dc files exist, fallback to global."""
        loader = ConfigLoader(FIXTURES)
        result = loader.merge("tenant-b", "prod", "dc-missing")
        # tenant-b has application.yml but prod and dc don't exist
        # global + tenant-b should merge
        assert result["spring"]["application"]["name"] == "my-app-tenant-b"
        assert result["spring"]["datasource"]["driver-class-name"] == "org.postgresql.Driver"

    def test_merge_all_layers_tenant_a_dev_dc1(self):
        loader = ConfigLoader(FIXTURES)
        result = loader.merge("tenant-a", "dev", "dc1")

        # global → tenant-a overrides app name
        assert result["spring"]["application"]["name"] == "my-app-tenant-a"

        # dev layer overrides pool size to 5
        assert result["spring"]["datasource"]["hikari"]["maximum-pool-size"] == 5

        # dc1 layer overrides the DB URL
        assert "dc1-dev-db.example.com" in result["spring"]["datasource"]["url"]

        # list unique merge: global has [health, info], tenant adds metrics, dc1 adds prometheus
        endpoints = result["management"]["endpoints"]["web"]["exposure"]["include"]
        assert "health" in endpoints
        assert "info" in endpoints
        assert "metrics" in endpoints
        assert "prometheus" in endpoints
        assert len(endpoints) == len(set(endpoints))  # no duplicates

        # feature flags: new-ui from tenant-a, dark-mode from dev
        assert result["feature-flags"]["new-ui"] is True
        assert result["feature-flags"]["dark-mode"] is True

    def test_merge_returns_sources(self):
        loader = ConfigLoader(FIXTURES)
        result, sources = loader.merge_with_sources("tenant-a", "dev", "dc1")
        assert len(sources) == 4
        names = [s.name for s in sources]
        assert all(n == "application.yml" for n in names)

    def test_merge_tenant_a_prod_dc1(self):
        loader = ConfigLoader(FIXTURES)
        result = loader.merge("tenant-a", "prod", "dc1")

        # prod overrides logging to WARN
        assert result["logging"]["level"]["root"] == "WARN"
        # prod hikari pool 50
        assert result["spring"]["datasource"]["hikari"]["maximum-pool-size"] == 50
        # dc1 prod URL
        assert "dc1-prod-db.example.com" in result["spring"]["datasource"]["url"]

    def test_missing_datacenter_falls_back_gracefully(self):
        loader = ConfigLoader(FIXTURES)
        result = loader.merge("tenant-b", "dev", "nonexistent-dc")
        # Should still merge global + tenant-b + dev
        assert result["spring"]["datasource"]["url"] == "jdbc:postgresql://dev-db:5432/tenant_b_dev"
        assert result["logging"]["level"]["root"] == "DEBUG"
