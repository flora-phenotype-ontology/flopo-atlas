"""The build: checked RDF in, a data directory out."""

from __future__ import annotations

import json
from pathlib import Path

import pyoxigraph as ox
import pytest

from conftest import EXAMPLES
from flopo_atlas.build import FB, InputError, build, discover

PO = EXAMPLES / "ontology" / "po-excerpt.obo"
PATO = EXAMPLES / "ontology" / "pato-excerpt.obo"
LOCAL = "/hom" + "e/someone"  # the start of a path on somebody's machine


def _store(data: Path) -> ox.Store:
    store = ox.Store()
    manifest = json.loads((data / "manifest.json").read_text())
    for name, entry in manifest.items():
        store.load(path=str(data / entry["file"]), format=ox.RdfFormat.N_TRIPLES, to_graph=ox.NamedNode(entry["graph"]))
    return store


def _select(store: ox.Store, query: str) -> list[dict]:
    result = store.query(query, use_default_graph_as_union=True)
    return [{str(v.value): s[v].value for v in result.variables if s[v] is not None} for s in result]


def test_discover_names_the_graphs_of_the_input_files():
    found = discover(EXAMPLES / "rdf")
    assert sorted(found) == ["annotation-classes", "conflicts", "demo-a/index", "demo-a/places", "demo-b/index",
                             "merged", "taxa"]


def test_build_counts_records_taxa_and_sources(example_data):
    summary = json.loads((example_data / "summary.json").read_text())
    assert summary["demo-a"]["assertions"] == 15 and summary["demo-b"]["assertions"] == 11
    assert summary["demo-a"]["gate_accepted"] == 15 and summary["demo-a"]["pending"] == 1
    assert summary["demo-a"]["occurrences"] == 3 and summary["demo-a"]["growth_traits"] == 1
    # the figures of the sources table are used when it has them
    assert summary["demo-a"]["phenotype_rows"] == 17 and summary["demo-a"]["rows_formalized"] == 15
    assert summary["taxa"]["taxa"] == 5 and summary["taxa"]["families"] == 3
    assert summary["taxa"]["per_source"] == {"demo-a": 3, "demo-b": 4} and summary["taxa"]["in_all_sources"] == 2
    assert summary["merged_ranges"] == 1 and summary["conflicts"] == {"exclusive values": 1}
    assert summary["unlabelled_terms"] == []


def test_build_writes_manifest_with_relative_files_and_graph_names(example_data):
    manifest = json.loads((example_data / "manifest.json").read_text())
    assert list(manifest)[:3] == ["demo-a/index", "demo-a/places", "demo-b/index"] and manifest["vocab"]["file"] == "rdf/vocab.nt"
    assert all(not Path(entry["file"]).is_absolute() for entry in manifest.values())
    assert manifest["taxa"]["graph"].endswith("/saudi-flora/graph/taxa")
    assert (example_data / "attributes.json").exists() and (example_data / "patterns.json").exists()


def test_build_derives_groups_and_labels_for_every_record(example_data):
    store = _store(example_data)
    rows = _select(store, f"""SELECT ?r ?og ?tg WHERE {{ ?r a <{FB}TraitRecord> . OPTIONAL {{ ?r <{FB}organGroup> ?og }}
                              OPTIONAL {{ ?r <{FB}traitGroup> ?tg }} }}""")
    assert len(rows) == 26 and all(r.get("og") and r.get("tg") for r in rows)
    groups = {r["r"]: (r["og"].rsplit("#", 1)[1].removeprefix("organ-"), r["tg"].rsplit("#", 1)[1].removeprefix("trait-")) for r in rows}
    labelled = _select(store, f"""SELECT ?l WHERE {{ ?r a <{FB}TraitRecord> ; <http://www.w3.org/2000/01/rdf-schema#label> ?l
                                  FILTER(?l = "leaf length 3–6 cm") }}""")
    assert labelled, "the label written in the input is kept"
    assert ("leaf", "colour") in groups.values() and ("flower", "colour") in groups.values()
    assert ("leaf", "size") in groups.values() and ("plant", "habit") in groups.values()


def test_vocab_graph_labels_terms_and_adds_synonyms(example_data):
    store = _store(example_data)
    rows = _select(store, """PREFIX obo: <http://purl.obolibrary.org/obo/> PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
        PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
        SELECT ?l ?alt WHERE { obo:FLOPO_0987002 rdfs:label ?l ; skos:altLabel ?alt }""")
    assert {r["l"] for r in rows} == {"frutescent habit"} and {r["alt"] for r in rows} == {"shrub growth form", "shrub habit"}
    labels = _select(store, """PREFIX obo: <http://purl.obolibrary.org/obo/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
        SELECT ?l WHERE { obo:PO_0025034 rdfs:label ?l }""")
    assert labels == [{"l": "leaf"}]


def test_a_record_that_has_its_groups_keeps_them(tmp_path):
    src = tmp_path / "in"
    src.mkdir()
    (src / "taxa.nt").write_text(f"<http://phenomebrowser.net/flopo/taxon/t> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <{FB}Taxon> .\n")
    rec = "<http://phenomebrowser.net/flopo/flora-assertion/r1>"
    (src / "one-index.nt").write_text(
        f"{rec} <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <{FB}TraitRecord> .\n"
        f"{rec} <{FB}bearer> <http://purl.obolibrary.org/obo/PO_0025034> .\n"
        f"{rec} <{FB}quality> <http://purl.obolibrary.org/obo/PATO_0000323> .\n"
        f"{rec} <{FB}taxon> <http://phenomebrowser.net/flopo/taxon/t> .\n"
        f"{rec} <{FB}source> <http://phenomebrowser.net/flopo/saudi-flora/source/one> .\n"
        f'{rec} <{FB}status> "accepted" .\n{rec} <{FB}text> "white" .\n{rec} <{FB}negated> "false"^^<http://www.w3.org/2001/XMLSchema#boolean> .\n'
        f"{rec} <{FB}organGroup> <{FB}organ-root> .\n"
        f"{rec} <{FB}traitGroup> <{FB}trait-shape> .\n"
        f'{rec} <http://www.w3.org/2000/01/rdf-schema#label> "mine" .\n')
    out = tmp_path / "out"
    out.mkdir()
    build(src, out, PO, PATO)
    text = (out / "rdf" / "one-index.nt").read_text()
    assert text.count(f"<{FB}organGroup>") == 1 and text.count(f"<{FB}traitGroup>") == 1 and "mine" in text
    assert json.loads((out / "summary.json").read_text())["one"]["phenotype_rows"] == 1  # no table: records stand in


def test_unknown_file_names_and_missing_parts_are_errors(tmp_path):
    src = tmp_path / "in"
    src.mkdir()
    (src / "misspelt.ttl").write_text("")
    with pytest.raises(InputError, match="unknown input files: misspelt.ttl"):
        discover(src)
    (src / "misspelt.ttl").unlink()
    with pytest.raises(InputError, match="no <source>-index"):
        discover(src)
    (src / "a-index.nt").write_text("")
    with pytest.raises(InputError, match="no taxa"):
        discover(src)


def test_local_paths_and_secrets_in_the_data_stop_the_build(tmp_path):
    src = tmp_path / "in"
    src.mkdir()
    (src / "taxa.nt").write_text(f'<http://phenomebrowser.net/flopo/taxon/t> <{FB}family> "Aaceae" .\n')
    (src / "a-index.nt").write_text(
        f'<http://phenomebrowser.net/flopo/flora-assertion/r> <{FB}text> "read from {LOCAL}/flora.txt" .\n'
        f'<http://phenomebrowser.net/flopo/flora-assertion/r> <{FB}source> <http://localhost:3030/x> .\n')
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(InputError, match="2 problems"):
        build(src, out, PO, PATO)
    build(src, out, PO, PATO, allow_problems=True)  # the reader may go on at their own risk


def test_a_syntax_error_names_the_file(tmp_path):
    src = tmp_path / "in"
    src.mkdir()
    (src / "taxa.ttl").write_text("<a> <b> .\n")
    (src / "a-index.ttl").write_text("")
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(InputError, match="taxa.ttl"):
        build(src, out, PO, PATO)


def test_sources_table_for_an_unknown_source_is_an_error(tmp_path):
    from flopo_atlas.build import read_sources

    table = tmp_path / "sources.tsv"
    table.write_text("key\ttitle\nghost\tGhost flora\n")
    with pytest.raises(InputError, match="ghost"):
        read_sources(table, ["a"])
    assert read_sources(None, ["a"]) == {"a": {"key": "a", "title": "a", "short": "a"}}


def test_a_record_the_site_could_not_show_is_a_problem(tmp_path):
    src = tmp_path / "in"
    src.mkdir()
    (src / "taxa.nt").write_text(f"<http://phenomebrowser.net/flopo/taxon/t> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <{FB}Taxon> .\n")
    rec = "<http://phenomebrowser.net/flopo/flora-assertion/r1>"
    (src / "one-index.nt").write_text(
        f"{rec} <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <{FB}TraitRecord> .\n"
        f"{rec} <{FB}taxon> <http://phenomebrowser.net/flopo/taxon/elsewhere> .\n"
        f"{rec} <{FB}source> <http://phenomebrowser.net/flopo/saudi-flora/source/other> .\n"
        f"{rec} <{FB}bearer> <http://purl.obolibrary.org/obo/PO_0025034> .\n")
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(InputError) as caught:
        build(src, out, PO, PATO)
    message = str(caught.value)
    assert "no fb:status" in message and "no fb:text" in message and "no fb:quality" in message
    assert "taxon/elsewhere" in message and "saudi-flora/source/other in one-index" in message
