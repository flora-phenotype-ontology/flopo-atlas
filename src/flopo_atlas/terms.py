"""Write the FLOPO terms table the build needs from a FLOPO release in OWL.

    flopo-atlas terms flopo.owl -o flopo-terms.tsv

The table has one row per FLOPO class that has a label: ``iri`` (a CURIE such as ``FLOPO:0987002``),
``label``, ``synonyms`` (joined by ``|``) and ``parent``, the nearest class of the Plant Ontology (PO)
or PATO above it through ``rdfs:subClassOf``. Classes with an equivalence axiom (the phenotype
classes) are listed too; their ``parent`` is found the same way when one exists. Deprecated classes are left out.

The build uses ``parent`` to place a FLOPO class in a plant-part group or a trait group, and to
find its attribute for the Compare page.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

OBO = "http://purl.obolibrary.org/obo/"
SYNONYM_PROPERTIES = [
    "http://www.geneontology.org/formats/oboInOwl#hasExactSynonym",
    "http://www.geneontology.org/formats/oboInOwl#hasRelatedSynonym",
    "http://www.geneontology.org/formats/oboInOwl#hasNarrowSynonym",
    "http://www.geneontology.org/formats/oboInOwl#hasBroadSynonym",
]


def terms_from_graph(graph) -> list[dict[str, str]]:
    """Rows of the terms table from an rdflib graph holding a FLOPO release."""

    from rdflib import RDFS, URIRef
    from rdflib.namespace import OWL

    labels, synonyms, parents, deprecated = {}, {}, {}, set()
    for cls, label in graph.subject_objects(RDFS.label):
        if isinstance(cls, URIRef) and str(cls).startswith(OBO + "FLOPO_"):
            labels[str(cls)] = str(label)
    for prop in SYNONYM_PROPERTIES:
        for cls, text in graph.subject_objects(URIRef(prop)):
            synonyms.setdefault(str(cls), set()).add(str(text))
    for cls in graph.subjects(OWL.deprecated, None):
        deprecated.add(str(cls))
    for cls, parent in graph.subject_objects(RDFS.subClassOf):
        if isinstance(cls, URIRef) and isinstance(parent, URIRef):
            parents.setdefault(str(cls), []).append(str(parent))

    def nearest(cls: str) -> str:
        seen, queue = {cls}, [cls]
        while queue:
            for parent in sorted(parents.get(queue.pop(0), [])):
                if parent.startswith((OBO + "PO_", OBO + "PATO_")):
                    return parent
                if parent not in seen:
                    seen.add(parent)
                    queue.append(parent)
        return ""

    rows = []
    for cls in sorted(labels):
        if cls in deprecated:
            continue
        rows.append({
            "iri": cls.removeprefix(OBO).replace("_", ":", 1),
            "label": labels[cls],
            "synonyms": "|".join(sorted(synonyms.get(cls, set()) - {labels[cls]})),
            "parent": nearest(cls).removeprefix(OBO).replace("_", ":", 1),
        })
    return rows


def main(argv: list[str] | None = None) -> None:
    """Command line of ``flopo-atlas terms``."""

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ontology", type=Path, help="FLOPO release (RDF/XML or Turtle)")
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args(argv)
    from rdflib import Graph

    graph = Graph().parse(str(args.ontology), format="turtle" if args.ontology.suffix == ".ttl" else "xml")
    rows = terms_from_graph(graph)
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, ["iri", "label", "synonyms", "parent"], delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} FLOPO classes written to {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
