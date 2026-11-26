"""Shared fixtures: the example data, built once per test session."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


@pytest.fixture(scope="session")
def example_data(tmp_path_factory) -> Path:
    """A data directory built from the example RDF."""

    from flopo_atlas.build import build

    out = tmp_path_factory.mktemp("data")
    build(EXAMPLES / "rdf", out, EXAMPLES / "ontology" / "po-excerpt.obo", EXAMPLES / "ontology" / "pato-excerpt.obo",
          EXAMPLES / "ontology" / "flopo-terms.tsv", patterns=EXAMPLES / "patterns.json")
    return out


@pytest.fixture(scope="session")
def example_release(example_data, tmp_path_factory) -> Path:
    """A release (rdf, web, downloads, description) made from the example data."""

    from flopo_atlas import downloads, metadata, release

    out = tmp_path_factory.mktemp("releases")
    path = release.build("20260101-1200", out, example_data)
    downloads.build(path, jobs=2)
    metadata.build(path, out / "no-history.tsv")
    return path


@pytest.fixture()
def examples_module():
    """The module that writes the example data."""

    sys.path.insert(0, str(EXAMPLES))
    try:
        import make_example

        yield make_example
    finally:
        sys.path.remove(str(EXAMPLES))
        sys.modules.pop("make_example", None)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))
