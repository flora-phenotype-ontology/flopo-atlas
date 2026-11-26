"""Smaller parts: terms table, vocabulary groups, places, taxon index, command line, example data."""

from __future__ import annotations

import csv
import gzip
import json
from pathlib import Path

import pytest

from conftest import EXAMPLES
from flopo_atlas import cli, places, taxa_index
from flopo_atlas.terms import terms_from_graph
from flopo_atlas.vocab import Vocabulary

OWL = """
@prefix obo: <http://purl.obolibrary.org/obo/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix oio: <http://www.geneontology.org/formats/oboInOwl#> .
obo:FLOPO_0000010 a owl:Class ; rdfs:label "tree habit class" ; rdfs:subClassOf obo:PATO_0000051 ; oio:hasExactSynonym "tree" .
obo:FLOPO_0000011 a owl:Class ; rdfs:label "small tree habit" ; rdfs:subClassOf obo:FLOPO_0000010 ; oio:hasRelatedSynonym "treelet", "tree" .
obo:FLOPO_0000012 a owl:Class ; rdfs:label "old term" ; owl:deprecated true ; rdfs:subClassOf obo:PATO_0000051 .
obo:FLOPO_0000013 a owl:Class ; rdfs:label "floating class" .
"""


def test_terms_table_has_label_synonyms_and_the_nearest_po_or_pato_parent():
    from rdflib import Graph

    rows = {r["iri"]: r for r in terms_from_graph(Graph().parse(data=OWL, format="turtle"))}
    assert sorted(rows) == ["FLOPO:0000010", "FLOPO:0000011", "FLOPO:0000013"]  # deprecated left out
    assert rows["FLOPO:0000010"]["parent"] == "PATO:0000051" and rows["FLOPO:0000010"]["synonyms"] == "tree"
    assert rows["FLOPO:0000011"]["parent"] == "PATO:0000051"  # through the FLOPO class above it
    assert rows["FLOPO:0000011"]["synonyms"] == "tree|treelet"
    assert rows["FLOPO:0000013"]["parent"] == ""


def test_terms_command_writes_the_table(tmp_path):
    owl = tmp_path / "flopo.ttl"
    owl.write_text(OWL)
    out = tmp_path / "terms.tsv"
    assert cli.main(["terms", str(owl), "-o", str(out)]) == 0
    with out.open(encoding="utf-8", newline="") as handle:
        assert [r["iri"] for r in csv.DictReader(handle, delimiter="\t")] == ["FLOPO:0000010", "FLOPO:0000011", "FLOPO:0000013"]


def test_vocabulary_groups_parts_and_traits_from_the_ontologies():
    vocab = Vocabulary(EXAMPLES / "ontology" / "po-excerpt.obo", EXAMPLES / "ontology" / "pato-excerpt.obo",
                       EXAMPLES / "ontology" / "flopo-terms.tsv")
    assert [vocab.organ_group(t) for t in ("PO:0025034", "PO:0009032", "PO:0009001", "PO:0009010", "PO:0000003")] == \
        ["leaf", "flower", "fruit", "seed", "plant"]
    assert vocab.trait_group("PATO:0000323") == "colour" and vocab.trait_group("PATO:0001891") == "shape"
    assert vocab.trait_group("PATO:0000122") == "size" and vocab.trait_group("FLOPO:0987002") == "habit"
    assert vocab.label("PO:0025034") == "leaf" and vocab.label("FLOPO:0987002") == "frutescent habit"
    assert vocab.label("PO:9999999") == "PO:9999999"  # unknown: the identifier itself
    assert "shrub habit" in vocab.other_names("FLOPO:0987002")


def test_places_count_taxa_by_country_and_by_flora_area(example_data):
    result = places.aggregate(example_data / "rdf")
    assert result["records"] == 3 and result["matched"] == 3
    assert result["countries"]["KEN"]["taxa_places"] == 2 and result["countries"]["TZA"]["records"] == 1
    assert result["_taxa"]["KEN"] == {"http://phenomebrowser.net/flopo/taxon/example-florula-exemplaris",
                                      "http://phenomebrowser.net/flopo/taxon/example-florula-minor"}
    # a regional flora puts all the taxa it describes into its area
    wider = places.aggregate(example_data / "rdf", {"demo-a": ["UGA"]})
    assert wider["countries"]["UGA"]["taxa_flora"] == 3 and wider["countries"]["UGA"]["floras"] == {"demo-a": 3}


def test_countries_of_names_countries_provinces_and_lists():
    names = places.gazetteer()
    assert places.countries_of("Kenya", names) == {"KEN"}
    assert places.countries_of("Yunnan, China", names) == {"CHN"}
    assert places.countries_of("Kenya; Uganda", names) == {"KEN", "UGA"}
    assert places.countries_of("somewhere in the hills", names) == set()


def test_taxon_index_lists_taxa_with_family_sources_and_record_counts(example_data, tmp_path):
    taxa_index.main([str(example_data / "rdf"), str(tmp_path)])
    index = json.loads((tmp_path / "taxa.json").read_text())
    assert index["families"] == ["Demoplantaceae", "Exemplariaceae", "Testiaceae"]
    row = next(r for r in index["taxa"] if r[0] == "example-florula-exemplaris")
    assert row[1] == "Florula exemplaris" and row[4] == 11 and row[5] == [0, 1]
    country = json.loads((tmp_path / "country-taxa.json").read_text())
    assert len(country["KEN"]) == 2


def test_command_line_runs_a_step_and_reports_unknown_commands(tmp_path, capsys):
    assert cli.main([]) == 0
    assert cli.main(["nonesuch"]) == 2
    assert "flopo-atlas build" in capsys.readouterr().out
    out = tmp_path / "data"
    out.mkdir()
    assert cli.main(["build", "--input", str(EXAMPLES / "rdf"), "--out", str(out), "--po", str(EXAMPLES / "ontology/po-excerpt.obo"),
                     "--pato", str(EXAMPLES / "ontology/pato-excerpt.obo")]) == 0
    assert (out / "summary.json").exists()


def test_the_example_files_are_what_the_script_writes(examples_module, tmp_path):
    examples_module.main(tmp_path)
    for path in sorted(tmp_path.rglob("*")):
        if path.is_file():
            assert path.read_text(encoding="utf-8") == (EXAMPLES / path.relative_to(tmp_path)).read_text(encoding="utf-8"), path.name


def test_example_files_stay_small():
    sizes = [p.stat().st_size for p in EXAMPLES.rglob("*") if p.is_file()]
    assert max(sizes) < 50_000 and sum(sizes) < 200_000


def test_downloads_are_written_with_gzip_when_pigz_is_missing(example_release, tmp_path, monkeypatch):
    import shutil

    from flopo_atlas import downloads

    copy = tmp_path / "release"
    shutil.copytree(example_release, copy, ignore=shutil.ignore_patterns("downloads", "downloads.json"))
    monkeypatch.setattr(downloads, "_PIGZ", None)
    downloads.build(copy, jobs=2)
    with gzip.open(copy / "downloads" / "tsv" / "traits-all.tsv.gz", "rt", encoding="utf-8") as handle:
        assert len(handle.read().splitlines()) == 1 + 26
    with gzip.open(copy / "downloads" / "rdf" / "plain-records.nt.gz", "rt", encoding="utf-8") as handle:
        assert "TraitRecord" in handle.read()
