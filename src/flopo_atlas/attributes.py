"""The attribute of every quality value, for the Compare page of the atlas (attributes.json).

Two statements are comparable when they are about the same entity and their qualities are values
of the same attribute; the attribute of a PATO value is its most specific superclass in PATO's
``attribute_slim`` (doi:10.1093/bib/bbx035, "Direct and
comparative phenotype descriptions"). This writes the result for every PATO quality
and every FLOPO value class of the terms table (through its nearest PATO class, column ``parent``),
so the browser does not have to walk the hierarchy.

    {"of": {value id: attribute id}, "label": {attribute id: name}}

Identifiers are local names (``PATO_0000453``).

    python -m flopo_atlas.attributes PATO.obo OUT.json [FLOPO_TERMS.tsv]
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from flopo_atlas.vocab import curie, parse_obo


def nearest_attribute(terms, pato_id: str, attribute_ids: set[str]) -> str:
    """The nearest ``is_a`` ancestor (the term itself included) that is an attribute, breadth first."""

    frontier, seen = [pato_id], set()
    while frontier:
        current = frontier.pop(0)
        if current in attribute_ids:
            return current
        seen.add(current)
        term = terms.get(current.replace("_", ":", 1))
        frontier += [p.replace(":", "_", 1) for p in (term.is_a if term else []) if p.replace(":", "_", 1) not in seen]
    return pato_id


def _subsets(path: Path) -> dict[str, set[str]]:
    """PATO subset name -> ids (local names), obsolete terms left out."""

    out: dict[str, set[str]] = {}
    current, tags, obsolete = "", [], False

    def close() -> None:
        if current and not obsolete:
            for tag in tags:
                out.setdefault(tag, set()).add(current)

    for line in path.open(encoding="utf-8"):
        line = line.rstrip("\n")
        if line.startswith("["):
            close()
            current, tags, obsolete = "", [], False
        elif line.startswith("id: PATO:"):
            current = line[4:].strip().replace(":", "_", 1)
        elif line.startswith("subset: "):
            tags.append(line[8:].split()[0])
        elif line == "is_obsolete: true":
            obsolete = True
    close()
    return out


def build(pato: Path, flopo_terms: Path | None = None) -> dict:
    """``{"of": {value: attribute}, "label": {attribute: name}}`` for the qualities of a PATO file and, if
    given, the FLOPO classes of a terms table whose ``parent`` is a PATO class."""

    terms = parse_obo(pato)
    subsets = _subsets(pato)
    attributes = subsets.get("attribute_slim", set())
    of: dict[str, str] = {}
    for term in terms.values():
        if not term.id.startswith("PATO:"):
            continue
        local = term.id.replace(":", "_", 1)
        attribute = nearest_attribute(terms, local, attributes)
        if attribute in attributes:  # a quality under no attribute is comparable with nothing
            of[local] = attribute
    if flopo_terms is not None:
        with Path(flopo_terms).open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle, delimiter="\t"):
                parent = curie(row.get("parent") or "").replace(":", "_", 1)
                if parent.startswith("PATO_"):
                    attribute = nearest_attribute(terms, parent, attributes)
                    if attribute in attributes:
                        of[curie(row["iri"]).replace(":", "_", 1)] = attribute
    used = sorted(set(of.values()))
    return {
        "of": dict(sorted(of.items())),
        "label": {a: terms[a.replace("_", ":", 1)].name for a in used},
    }


def main(argv: list[str] | None = None) -> None:
    """Command line: ``attributes PATO.obo OUT.json [FLOPO_TERMS.tsv]``."""

    args = sys.argv[1:] if argv is None else argv
    target = Path(args[1])
    target.write_text(json.dumps(build(Path(args[0]), Path(args[2]) if len(args) > 2 else None),
                                 ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    data = json.loads(target.read_text())
    print(f"{target}: {len(data['of'])} values, {len(data['label'])} attributes")


if __name__ == "__main__":
    main()
