"""
Deep merge logic for Spring Boot YAML configurations.

Merge semantics:
- Dicts: recursively merged; later values override earlier ones for scalar leaves.
- Lists: uniquely merged — items from later configs are appended only if not
  already present (order-preserving deduplication).
- Scalars: later value wins.
"""

from typing import Any


def _unique_list_merge(base: list, override: list) -> list:
    """Return a new list containing all items from base, then any items from
    override that are not already in the result (preserving order)."""
    seen: list[Any] = list(base)
    for item in override:
        if item not in seen:
            seen.append(item)
    return seen


def deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge *override* into *base*, returning a new dict.

    Rules:
    - If both values are dicts → recurse.
    - If both values are lists → unique-merge (dedup, order-preserving).
    - Otherwise → override value wins.
    """
    result = dict(base)
    for key, override_val in override.items():
        base_val = result.get(key)
        if isinstance(base_val, dict) and isinstance(override_val, dict):
            result[key] = deep_merge(base_val, override_val)
        elif isinstance(base_val, list) and isinstance(override_val, list):
            result[key] = _unique_list_merge(base_val, override_val)
        else:
            result[key] = override_val
    return result


def merge_layers(layers: list[dict]) -> dict:
    """Merge an ordered list of config dicts from lowest to highest priority."""
    result: dict = {}
    for layer in layers:
        result = deep_merge(result, layer)
    return result
