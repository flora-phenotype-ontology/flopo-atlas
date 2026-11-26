"""Write the example data of flopo-atlas: two invented floras, five invented taxa.

    python examples/make_example.py

Everything here is made up for this repository. The taxa are not real, the sentences are not from
any flora, and the numbers mean nothing. The script writes Turtle files into ``examples/rdf/``, the
terms table into ``examples/ontology/`` and ``examples/patterns.json``. The files are small enough to
read; the script shows how records are put together (see ``docs/reference.md`` for the formats).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE  # where the files are written; main() can take another directory
BASE = "http://phenomebrowser.net/flopo/"
UNIT = {"cm": "UO_0000015", "mm": "UO_0000016", "m": "UO_0000008"}

PREFIXES = f"""@prefix fb: <{BASE}browse#> .
@prefix obo: <http://purl.obolibrary.org/obo/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix prov: <http://www.w3.org/ns/prov#> .
@prefix geo: <http://www.opengis.net/ont/geosparql#> .
"""

SOURCES = [
    # key, title, short, area, rows the invented transcription gave, rows that became records
    ("demo-a", "Example Flora A (invented for this repository)", "Example A", "", 17, 15),
    ("demo-b", "Example Flora B (invented for this repository)", "Example B", "", 12, 11),
]

# taxon key -> (name, family)
TAXA = {
    "example-florula-exemplaris": ("Florula exemplaris", "Exemplariaceae"),
    "example-florula-minor": ("Florula minor", "Exemplariaceae"),
    "example-demoplanta-alba": ("Demoplanta alba", "Demoplantaceae"),
    "example-demoplanta-spinosa": ("Demoplanta spinosa", "Demoplantaceae"),
    "example-testia-viridis": ("Testia viridis", "Testiaceae"),
}

# (source, taxon, sentence, [records]); a record is (bearer, quality, attribute, negated, low, high, unit, words)
# words: the part of the sentence the record comes from
DESCRIPTIONS = [
    ("demo-a", "example-florula-exemplaris",
     "Shrub 1-3 m tall. Leaves ovate, 3-6 cm long, glabrous. Petals white, 4 mm long. Stem not spiny. Fruit a capsule.", [
         ("PO_0000003", "FLOPO_0987002", "", False, None, None, "", "Shrub"),
         ("PO_0000003", "PATO_0000119", "", False, 1, 3, "m", "1-3 m tall"),
         ("PO_0025034", "PATO_0001891", "PATO_0000052", False, None, None, "", "Leaves ovate"),
         ("PO_0025034", "PATO_0000122", "", False, 3, 6, "cm", "3-6 cm long"),
         ("PO_0025034", "PATO_0000453", "", False, None, None, "", "glabrous"),
         ("PO_0009032", "PATO_0000323", "PATO_0000014", False, None, None, "", "Petals white"),
         ("PO_0009032", "PATO_0000122", "", False, 4, 4, "mm", "4 mm long"),
         ("PO_0009047", "PATO_0001365", "", True, None, None, "", "Stem not spiny"),
     ]),
    ("demo-a", "example-florula-minor",
     "Herb to 30 cm. Leaves linear, 1-2 cm long. Flowers pink.", [
         ("PO_0000003", "PATO_0000119", "", False, None, 30, "cm", "to 30 cm"),
         ("PO_0025034", "PATO_0001199", "PATO_0000052", False, None, None, "", "Leaves linear"),
         ("PO_0025034", "PATO_0000122", "", False, 1, 2, "cm", "1-2 cm long"),
         ("PO_0009046", "PATO_0000954", "PATO_0000014", False, None, None, "", "Flowers pink"),
     ]),
    ("demo-a", "example-demoplanta-spinosa",
     "Stems spiny. Leaves pubescent. Flowers yellow.", [
         ("PO_0009047", "PATO_0001365", "", False, None, None, "", "Stems spiny"),
         ("PO_0025034", "PATO_0000455", "", False, None, None, "", "Leaves pubescent"),
         ("PO_0009046", "PATO_0000324", "PATO_0000014", False, None, None, "", "Flowers yellow"),
     ]),
    ("demo-b", "example-florula-exemplaris",
     "Leaves elliptic, 2.5-5 cm. Petals yellow.", [
         ("PO_0025034", "PATO_0000947", "PATO_0000052", False, None, None, "", "Leaves elliptic"),
         ("PO_0025034", "PATO_0000122", "", False, 2.5, 5, "cm", "2.5-5 cm"),
         ("PO_0009032", "PATO_0000324", "PATO_0000014", False, None, None, "", "Petals yellow"),
     ]),
    ("demo-b", "example-demoplanta-alba",
     "Tree 5-10 m. Leaves lanceolate. Flowers white. Fruit green.", [
         ("PO_0000003", "PATO_0000119", "", False, 5, 10, "m", "5-10 m"),
         ("PO_0025034", "PATO_0001877", "PATO_0000052", False, None, None, "", "Leaves lanceolate"),
         ("PO_0009046", "PATO_0000323", "PATO_0000014", False, None, None, "", "Flowers white"),
         ("PO_0009001", "PATO_0000320", "PATO_0000014", False, None, None, "", "Fruit green"),
     ]),
    ("demo-b", "example-demoplanta-spinosa",
     "Seeds red.", [
         ("PO_0009010", "PATO_0000322", "PATO_0000014", False, None, None, "", "Seeds red"),
     ]),
    ("demo-b", "example-testia-viridis",
     "Leaves green, glabrous. Fruit red.", [
         ("PO_0025034", "PATO_0000320", "PATO_0000014", False, None, None, "", "Leaves green"),
         ("PO_0025034", "PATO_0000453", "", False, None, None, "", "glabrous"),
         ("PO_0009001", "PATO_0000322", "PATO_0000014", False, None, None, "", "Fruit red"),
     ]),
]

PENDING = [  # statements the transcription found and no record covers yet
    ("demo-a", "example-florula-exemplaris", "capsule", "no ontology term: capsule",
     "Fruit a capsule.", "fruit", "capsule"),
]

LABELS = {  # for the label of a record; the build would fall back to the ontology labels
    "PO_0000003": "whole plant", "PO_0025034": "leaf", "PO_0009032": "petal", "PO_0009046": "flower",
    "PO_0009047": "stem", "PO_0009001": "fruit", "PO_0009010": "seed",
    "FLOPO_0987002": "frutescent habit", "PATO_0000119": "height", "PATO_0001891": "ovate",
    "PATO_0000122": "length", "PATO_0000453": "glabrous", "PATO_0000323": "white", "PATO_0001365": "spiny",
    "PATO_0001199": "linear", "PATO_0000954": "pink", "PATO_0000455": "pubescent", "PATO_0000324": "yellow",
    "PATO_0000947": "elliptic", "PATO_0001877": "lanceolate", "PATO_0000320": "green", "PATO_0000322": "red",
}


def digest(*parts: object, n: int = 24) -> str:
    return hashlib.sha256("\n".join(map(str, parts)).encode("utf-8")).hexdigest()[:n]


def q(text: str) -> str:
    """A Turtle string literal."""

    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def number(value: float) -> str:
    return f'"{value:g}"^^xsd:decimal'


def sentence_of(text: str, words: str) -> str:
    for part in text.replace("; ", ". ").split(". "):
        if words.split()[0].lower() in part.lower():
            return part.strip().rstrip(".") + "."
    return text


def label_of(bearer, quality, negated, low, high, unit):
    organ = LABELS[bearer]
    if low is not None or high is not None:
        fmt = lambda v: f"{v:g}"  # noqa: E731
        if low is None:
            value = f"up to {fmt(high)}"
        elif high is None or low == high:
            value = fmt(low)
        else:
            value = f"{fmt(low)}–{fmt(high)}"
        return f"{organ} {LABELS[quality]} {value} {unit}"
    return f"{organ} {'not ' if negated else ''}{LABELS[quality]}"


def write(name: str, text: str) -> None:
    (ROOT / "rdf").mkdir(exist_ok=True)
    (ROOT / "rdf" / name).write_text(PREFIXES + "\n" + text, encoding="utf-8")


def main(root: Path | None = None) -> None:
    """Write the example files under ``root`` (default: this directory)."""

    global ROOT
    ROOT = Path(root) if root else HERE
    (ROOT / "ontology").mkdir(parents=True, exist_ok=True)
    index: dict[str, list[str]] = {key: [] for key, *_ in SOURCES}
    classes: dict[str, str] = {}  # annotation class IRI -> its OWL definition
    records: list[dict] = []
    for source, taxon, text, rows in DESCRIPTIONS:
        t = f"<{BASE}taxon/{taxon}>"
        for i, (bearer, quality, attribute, negated, low, high, unit, words) in enumerate(rows):
            node = f"{BASE}flora-assertion/{digest(source, taxon, i, words)}"
            numeric = low is not None or high is not None
            lines = [
                f"<{node}> a fb:TraitRecord ;",
                f"  fb:taxon {t} ; fb:source <{BASE}saudi-flora/source/{source}> ;",
                f"  fb:bearer obo:{bearer} ; fb:quality obo:{quality} ;",
                "  fb:evidence obo:ECO_0007319 ; fb:status \"accepted\" ;",
                f"  fb:negated {'true' if negated else 'false'} ;",
                f"  fb:text {q(words)} ; fb:context {q(sentence_of(text, words))} ;",
                f"  rdfs:label {q(label_of(bearer, quality, negated, low, high, unit))}",
            ]
            if attribute:
                lines[-1] += f" ; fb:attribute obo:{attribute}"
            if numeric:
                if low is not None:
                    lines[-1] += f" ; fb:low {number(low)}"
                if high is not None:
                    lines[-1] += f" ; fb:high {number(high)}"
                lines[-1] += f" ; fb:unit obo:{UNIT[unit]} ; fb:unitSymbol {q(unit)}"
            else:  # the annotation class says what the plant is like; numeric records have no class here
                fac = f"{BASE}annotation-class/FAC_{digest(bearer, quality, negated, n=12)}"
                lines[-1] += f" ; fb:phenotypeClass <{fac}>"
                has = f"[ a owl:Restriction ; owl:onProperty obo:RO_0000053 ; owl:someValuesFrom obo:{quality} ]"
                body = f"[ a owl:Class ; owl:intersectionOf ( obo:{bearer} {has} ) ]"
                classes[fac] = f"[ a owl:Class ; owl:complementOf {body} ]" if negated else body
            lines[-1] += " ."
            lines.append(f"{t} fb:record <{node}> .")
            index[source].append("\n".join(lines))
            records.append({"node": node, "source": source, "taxon": taxon, "bearer": bearer, "quality": quality,
                            "low": low, "high": high, "unit": unit})
    for source, taxon, words, reason, text, entity, quality_text in PENDING:
        node = f"{BASE}saudi-flora/pending/{digest(source, taxon, words)}"
        index[source].append(
            f"<{node}> a fb:PendingStatement ; fb:taxon <{BASE}taxon/{taxon}> ; fb:source <{BASE}saudi-flora/source/{source}> ;\n"
            f"  fb:text {q(words)} ; fb:reason {q(reason)} ; fb:context {q(text)} ; fb:entityText {q(entity)} ; "
            f"fb:qualityText {q(quality_text)} .")
    for key, *_ in SOURCES:
        write(f"{key}-index.ttl", "\n\n".join(index[key]) + "\n")

    # taxa and the names the floras print
    out, seen = [], set()
    for key, (name, family) in TAXA.items():
        t = f"<{BASE}taxon/{key}>"
        out.append(f"{t} a fb:Taxon ; rdfs:label {q(name)} ; fb:family {q(family)} .")
        for source, taxon, *_ in DESCRIPTIONS:
            if taxon == key and (source, key) not in seen:
                seen.add((source, key))
                node = f"<{BASE}taxon-name/{key}/{source}/{digest(name, n=8)}>"
                out.append(f"{t} fb:printedName {node} .\n{node} fb:name {q(name)} ; fb:source <{BASE}saudi-flora/source/{source}> ; fb:page \"1\" .")
    write("taxa.ttl", "\n".join(out) + "\n")

    # places and growth traits of source A
    t1 = f"<{BASE}taxon/example-florula-exemplaris>"
    src = f"<{BASE}saudi-flora/source/demo-a>"
    places = [
        f"<{BASE}saudi-flora/occurrence/{digest('a', 1)}> a fb:Occurrence ; fb:taxon {t1} ; fb:source {src} ; fb:locality \"Kenya\" .",
        f"<{BASE}saudi-flora/occurrence/{digest('a', 2)}> a fb:Occurrence ; fb:taxon {t1} ; fb:source {src} ; fb:locality \"Tanzania\" ;\n"
        f"  fb:lat \"-6.37\"^^xsd:decimal ; fb:lon \"34.89\"^^xsd:decimal ;\n"
        f"  geo:asWKT \"POINT (34.89 -6.37)\"^^geo:wktLiteral .",
        f"<{BASE}saudi-flora/occurrence/{digest('a', 3)}> a fb:Occurrence ; fb:taxon <{BASE}taxon/example-florula-minor> ; fb:source {src} ; "
        f"fb:locality \"Kenya\" .",
        f"<{BASE}saudi-flora/growth/{digest('a', 'flowering')}> a fb:GrowthTrait ; fb:taxon {t1} ; fb:source {src} ;\n"
        f"  fb:trait \"flowering\" ; rdfs:label \"Flowering time\" ; fb:value \"March to May\" ; fb:month 3, 4, 5 .",
    ]
    write("demo-a-places.ttl", "\n\n".join(places) + "\n")

    # classes
    write("annotation-classes.ttl", "\n".join(f"<{fac}> a owl:Class ; owl:equivalentClass {body} ." for fac, body in classes.items()) + "\n")

    # a merged range and a contradiction, as the build of a real atlas finds them
    leaf_length = [r for r in records if r["taxon"] == "example-florula-exemplaris" and r["bearer"] == "PO_0025034" and r["quality"] == "PATO_0000122"]
    fac = f"{BASE}annotation-class/FAC_{digest('merged', 'leaf length', n=12)}"
    node = f"<{BASE}saudi-flora/merged/{digest('merged', t1)}>"
    merged = [
        f"<{fac}> a owl:Class ; owl:equivalentClass [ a owl:Class ; owl:intersectionOf ( obo:PO_0025034 "
        f"[ a owl:Restriction ; owl:onProperty obo:RO_0000053 ; owl:someValuesFrom obo:PATO_0000122 ] ) ] .",
        f"{node} a fb:MergedTrait ; fb:taxon {t1} ; rdfs:label \"leaf length 2.5–6 cm\" ; fb:bearer obo:PO_0025034 ;\n"
        f"  fb:attribute obo:PATO_0000122 ; fb:phenotypeClass <{fac}> ; fb:unit obo:UO_0000015 ; fb:unitSymbol \"cm\" ;\n"
        f"  fb:low {number(2.5)} ; fb:high {number(6)} ; fb:sourceCount 2 ;\n"
        "  fb:member " + ", ".join(f"<{r['node']}>" for r in leaf_length) + " ;\n"
        "  prov:wasDerivedFrom " + ", ".join(f"<{r['node']}>" for r in leaf_length) + " .",
    ]
    write("merged.ttl", "\n\n".join(merged) + "\n")
    petals = [r for r in records if r["taxon"] == "example-florula-exemplaris" and r["bearer"] == "PO_0009032" and r["quality"] in ("PATO_0000323", "PATO_0000324")]
    write("conflicts.ttl",
          f"<{BASE}saudi-flora/conflict/{digest('petal colour')}> a fb:Conflict ; fb:taxon {t1} ; fb:kind \"exclusive values\" ;\n"
          "  rdfs:comment \"colour: a petal is not both white and yellow\" ;\n"
          "  fb:member " + ", ".join(f"<{r['node']}>" for r in petals) + " ; fb:betweenSources true .\n")

    # the sources table
    (ROOT / "rdf" / "sources.tsv").write_text(
        "key\ttitle\tshort\tarea\tphenotype_rows\trows_formalized\n"
        + "".join("\t".join(map(str, row)) + "\n" for row in SOURCES), encoding="utf-8")

    # FLOPO terms the examples use (the table `flopo-atlas terms` writes from a FLOPO release)
    (ROOT / "ontology" / "flopo-terms.tsv").write_text(
        "iri\tlabel\tsynonyms\tparent\n"
        "FLOPO:0987001\tarborescent habit\ttree growth form|tree habit\tPATO:0000051\n"
        "FLOPO:0987002\tfrutescent habit\tshrub growth form|shrub habit\tPATO:0000051\n", encoding="utf-8")

    patterns = {
        "model": "<h3>The model in one page</h3><p>This page is a placeholder written for the example data. A real "
                 "deployment brings its own description of the annotation patterns.</p>",
        "intro": "<h3>What goes into OWL and what stays in RDF</h3><p>In the example, a record is a node of type "
                 "<code>fb:TraitRecord</code>; a qualitative record also has an annotation class.</p>",
        "patterns": [
            {"id": "00", "title": "Part and quality", "intent": "A part of the plant has a quality.",
             "wording": "\"leaves glabrous\", \"petals white\"",
             "selector": "?r fb:bearer ?b ; fb:quality ?q . FILTER NOT EXISTS { ?r fb:negated true } FILTER NOT EXISTS { ?r fb:low ?x }",
             "html": "<p>The record names a plant part and a quality.</p>",
             "source": "https://github.com/flora-phenotype-ontology/flopo-atlas/blob/main/docs/reference.md"},
            {"id": "01", "title": "Negation", "intent": "A part of the plant does not have a quality.",
             "wording": "\"stem not spiny\"", "selector": "?r fb:negated true .",
             "html": "<p>The record has <code>fb:negated true</code>.</p>",
             "source": "https://github.com/flora-phenotype-ontology/flopo-atlas/blob/main/docs/reference.md"},
        ],
    }
    (ROOT / "patterns.json").write_text(json.dumps(patterns, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
