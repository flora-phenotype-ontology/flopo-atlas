"""Labels and browse groups for the PO, PATO and FLOPO terms used in the annotations of the atlas.

The browser groups every bearer into an organ group (flower, leaf, fruit, ...) by its Plant
Ontology ``is_a``/``part_of`` ancestry, and every quality into a trait group (colour, shape, size,
...) by its PATO ``is_a`` ancestry.  FLOPO local terms are placed through their registry signature
(an EQ class's bearer and quality) or, for value modules, through their identifier block.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

OBO = "http://purl.obolibrary.org/obo/"

ORGAN_GROUPS: list[tuple[str, str, list[str]]] = [
    ("seed", "Seed", ["PO:0009010"]),
    ("fruit", "Fruit", ["PO:0009001", "PO:0006342"]),
    # Before flower and inflorescence: PO has the lemma under the floret (flower) and the awn and
    # glume under the spikelet (inflorescence), which split one grass spikelet over two groups.
    ("spikelet", "Grass spikelet (glumes, lemmas, awns)", ["PO:0009051"]),
    ("flower", "Flower", ["PO:0009046"]),
    ("inflorescence", "Inflorescence", ["PO:0009049"]),
    # Mosses and ferns: the spore capsule with its seta, calyptra, peristome and operculum, and the
    # spores. Before leaf: PO has the sporangium of a fern as part of its leaf.
    ("spore", "Spore capsule and spores (mosses, ferns)", ["PO:0025094", "PO:0030032", "PO:0030037", "PO:0025017"]),
    ("leaf", "Leaf", ["PO:0025034", "PO:0009025", "PO:0006001"]),
    ("root", "Root", ["PO:0009005", "PO:0025025"]),
    ("stem", "Stem, branches and spines", ["PO:0025029", "PO:0009047", "PO:0004518"]),
    ("surface", "Hairs and glands", ["PO:0000282"]),
    ("plant", "Whole plant", ["PO:0000003", "PO:0009006"]),
]

TRAIT_GROUPS: list[tuple[str, str, list[str]]] = [
    ("colour", "Colour", ["PATO:0000014"]),
    ("size", "Size and measurements", ["PATO:0000117"]),
    ("shape", "Shape", ["PATO:0000052"]),
    ("surface", "Surface and hairs", ["PATO:0000150"]),
    ("position", "Arrangement and position", ["PATO:0000140", "PATO:0000060"]),
    ("habit", "Habit and life cycle", ["PATO:0000050", "PATO:0001995", "PATO:0000165"]),
    ("presence", "Presence of structures", ["PATO:0000070"]),
    ("scent", "Scent", ["PATO:0000058", "PATO:0002190"]),
    ("structure", "Structure and texture", ["PATO:0000141", "PATO:0001018"]),
]


@dataclass
class OboTerm:
    """One term of an OBO file: name, parents (``is_a`` and ``part_of``) and synonyms."""

    id: str
    name: str = ""
    is_a: list[str] = field(default_factory=list)
    part_of: list[str] = field(default_factory=list)
    synonyms: list[str] = field(default_factory=list)
    other_names: list[str] = field(default_factory=list)  # synonyms of every scope, for search


def parse_obo(path: Path) -> dict[str, OboTerm]:
    """The terms of an OBO file by identifier (``PO:0025034``); a light reader of the ``[Term]`` stanzas."""

    terms: dict[str, OboTerm] = {}
    current: OboTerm | None = None
    for line in Path(path).open(encoding="utf-8"):
        line = line.rstrip("\n")
        if line == "[Term]":
            current = OboTerm("")
            continue
        if line.startswith("["):
            current = None
            continue
        if current is None:
            continue
        if line.startswith("id: "):
            current.id = line[4:].strip()
            terms[current.id] = current
        elif line.startswith("name: "):
            current.name = line[6:].strip()
        elif line.startswith("is_a: "):
            current.is_a.append(line[6:].split()[0])
        elif line.startswith("relationship: part_of "):
            current.part_of.append(line.split()[2])
        elif line.startswith("synonym: "):
            current.other_names.append(line.split('"')[1])
            if "EXACT" in line:
                current.synonyms.append(line.split('"')[1])
    return terms


def curie(identifier: str) -> str:
    """PO_0000003 / http://.../PO_0000003 -> PO:0000003."""

    local = identifier.rsplit("/", 1)[-1]
    return local.replace("_", ":", 1)


def iri(identifier: str) -> str:
    """``PO:0025034`` or ``PO_0025034`` -> the OBO IRI."""

    return OBO + curie(identifier).replace(":", "_", 1)


class Vocabulary:
    """Labels, synonyms and browse groups of the terms the data uses.

    ``po_obo`` and ``pato_obo`` are OBO files of the Plant Ontology and PATO. ``flopo_terms`` is
    an optional table (``iri``, ``label``, ``synonyms`` joined by ``|``, ``parent``) of FLOPO
    classes: the file written by ``flopo-atlas terms``.
    """

    def __init__(self, po_obo: Path, pato_obo: Path, flopo_terms: Path | None = None) -> None:
        self.po = parse_obo(po_obo)
        self.pato = parse_obo(pato_obo)
        # FLOPO:n -> (label, nearest PO or PATO class, synonyms)
        self.flopo: dict[str, tuple[str, str, list[str]]] = {}
        if flopo_terms is not None:
            with Path(flopo_terms).open(encoding="utf-8", newline="") as handle:
                for row in csv.DictReader(handle, delimiter="\t"):
                    synonyms = [x for x in (row.get("synonyms") or "").split("|") if x]
                    self.flopo[curie(row["iri"])] = (row["label"], curie(row.get("parent") or ""), synonyms)
        self._organ: dict[str, str] = {}
        self._trait: dict[str, str] = {}

    def label(self, identifier: str) -> str:
        """The name of a term, or its identifier if no ontology names it."""

        c = curie(identifier)
        for table in (self.po, self.pato):
            if c in table:
                return table[c].name
        return self.flopo.get(c, ("", "", []))[0] or c

    def other_names(self, identifier: str) -> list[str]:
        """Synonyms of every scope (PO, PATO from the OBO files; FLOPO from the terms table), so
        that a reader finds 'frutescent habit' under "shrub"."""

        c = curie(identifier)
        for table in (self.po, self.pato):
            if c in table:
                return sorted(set(table[c].other_names) - {table[c].name})
        if c in self.flopo:
            return sorted(set(self.flopo[c][2]) - {self.label(c)})
        return []

    def _ancestors(self, table: dict[str, OboTerm], start: str, part_of: bool) -> list[str]:
        seen, queue, order = {start}, [start], [start]
        while queue:
            term = table.get(queue.pop(0))
            if term is None:
                continue
            for parent in term.is_a + (term.part_of if part_of else []):
                if parent not in seen:
                    seen.add(parent)
                    queue.append(parent)
                    order.append(parent)
        return order

    def _flopo_bearer(self, c: str) -> str:
        """Nearest Plant Ontology class for a FLOPO anatomy class (the ``parent`` of the terms table)."""

        parent = self.flopo.get(c, ("", "", []))[1]
        return parent if parent.startswith("PO:") else ""

    def organ_group(self, bearer: str) -> str:
        """The plant-part group of a bearer (``leaf``, ``flower``, ...; ``other`` if none)."""

        c = curie(bearer)
        if c in self._organ:
            return self._organ[c]
        start = c if c.startswith("PO:") else self._flopo_bearer(c) or c
        ancestors = set(self._ancestors(self.po, start, part_of=True))
        group = "other"
        for key, _label, roots in ORGAN_GROUPS:
            if ancestors & set(roots):
                group = key
                break
        self._organ[c] = group
        return group

    def trait_group(self, quality: str, attribute: str = "") -> str:
        """The trait group of a quality (``colour``, ``shape``, ...; ``other`` if none)."""

        c = curie(quality)
        key = (c, curie(attribute) if attribute else "")
        cache_key = "|".join(key)
        if cache_key in self._trait:
            return self._trait[cache_key]
        group = "other"
        if c.startswith("FLOPO:"):
            number = int(c.split(":")[1])
            if 988000 <= number < 989000:
                group = "colour"
            elif 985000 <= number < 988000:
                group = "habit"
            else:
                parent = self.flopo.get(c, ("", "", []))[1]
                if parent.startswith("PATO:"):
                    group = self.trait_group(parent)
                if group == "other" and attribute:
                    group = self.trait_group(attribute)
        else:
            ancestors = set(self._ancestors(self.pato, c, part_of=False))
            for gkey, _label, roots in TRAIT_GROUPS:
                if ancestors & set(roots):
                    group = gkey
                    break
            if group == "other" and attribute and curie(attribute) != c:
                group = self.trait_group(attribute)
        self._trait[cache_key] = group
        return group
