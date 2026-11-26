"""Build the data of the atlas from checked RDF.

    flopo-atlas build --input DIR --out DATA_DIR --po po.obo --pato pato.obo [options]

The input directory holds RDF files in Turtle (``.ttl``) or N-Triples (``.nt``). Their names say
what they hold (the format of each is in ``docs/reference.md``):

``<source>-index``       the trait records of one source, in the ``fb:`` browse vocabulary
``<source>-places``      place records and growth or cultivation traits of one source (optional)
``<source>-assertions``  the OWL form of the records of one source (optional)
``taxa``                 the taxa and the names the sources print for them
``annotation-classes``   the OWL definition of every annotation class (optional)
``merged``, ``conflicts``  numeric ranges merged over sources, and contradictory records (optional)
``sources.tsv``          one line per source: key, title, short, area, counts (optional)

The build

1. checks the input for local paths, secrets and IRIs that do not belong (the checks of
   ``flopo-atlas check``, applied to the files);
2. writes every file as N-Triples into ``DATA_DIR/rdf/``, each under its own graph name in
   ``manifest.json``;
3. adds what a record lacks and the site needs: its plant-part group and trait group (from the
   Plant Ontology and PATO), and a label;
4. writes the graph ``vocab``: the label, synonyms and group of every term the data uses, the groups
   themselves, and the sources;
5. writes ``summary.json`` (counts per source and for the taxa), ``attributes.json`` (the attribute of
   every quality, for the Compare page) and, if given, ``patterns.json``.

The conversion of annotations into these files, and the checks of the annotations themselves
(shapes, gates, reasoner), are not done here: they belong to ``flopo_model``.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pyoxigraph as ox

from flopo_atlas.vocab import ORGAN_GROUPS, TRAIT_GROUPS, Vocabulary, curie, iri

BASE = "http://phenomebrowser.net/flopo/"
FB = BASE + "browse#"
GRAPH = BASE + "saudi-flora/graph/"
SOURCE = BASE + "saudi-flora/source/"
OBO = "http://purl.obolibrary.org/obo/"
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
RDFS_LABEL = "http://www.w3.org/2000/01/rdf-schema#label"
EVIDENCE = OBO + "ECO_0007319"  # author statement used in automatic assertion
UO_NAMES = {"UO_0000008": "meter", "UO_0000015": "centimeter", "UO_0000016": "millimeter",
            "UO_0000017": "micrometer", "UO_0000189": "count unit", "UO_0000190": "ratio"}
UO_SYMBOLS = {"UO_0000008": "m", "UO_0000015": "cm", "UO_0000016": "mm", "UO_0000017": "µm",
              "UO_0000189": "count", "UO_0000190": "ratio"}
SOURCE_FILE = re.compile(r"^(?P<key>[a-z0-9][a-z0-9-]*)-(?P<kind>index|places|assertions)$")
SHARED_FILES = {"taxa", "annotation-classes", "merged", "conflicts"}
FORMATS = {".ttl": ox.RdfFormat.TURTLE, ".nt": ox.RdfFormat.N_TRIPLES}
# a graph name -> the order in which graphs are listed (sources first, then the shared graphs)
SHARED_ORDER = ["annotation-classes", "merged", "conflicts", "taxa", "vocab"]
FORBIDDEN_IRI = re.compile(r"w3id\.org/flopo|^file:|//localhost[:/]|//127\.0\.0\.1[:/]")
FORBIDDEN_LITERAL = re.compile(r"(?:/home|/Users|/mnt|/srv|/var)/[A-Za-z0-9_.-]+|api[-_]?key|Bearer [A-Za-z0-9._-]{20,}", re.I)


class InputError(SystemExit):
    """The input cannot be built; the message says why."""


def discover(input_dir: Path) -> dict[str, Path]:
    """Graph name -> file for the RDF files of an input directory.

    ``demo-index.ttl`` is the graph ``demo/index``; the shared files keep their names. A file with
    another name is an error, so that a misspelt name does not silently drop a graph.
    """

    found: dict[str, Path] = {}
    unknown = []
    for path in sorted(input_dir.iterdir()):
        if path.suffix not in FORMATS:
            continue
        match = SOURCE_FILE.match(path.stem)
        if match:
            name = f"{match['key']}/{match['kind']}"
        elif path.stem in SHARED_FILES:
            name = path.stem
        else:
            unknown.append(path.name)
            continue
        if name in found:
            raise InputError(f"{path.name} and {found[name].name} are both the graph {name}")
        found[name] = path
    if unknown:
        raise InputError("unknown input files: " + ", ".join(unknown)
                         + "; names are <source>-index|places|assertions, taxa, annotation-classes, merged, conflicts")
    if not any(name.endswith("/index") for name in found):
        raise InputError(f"no <source>-index.ttl or .nt in {input_dir}")
    if "taxa" not in found:
        raise InputError(f"no taxa.ttl or .nt in {input_dir}")
    return found


def read_sources(table: Path | None, keys: list[str]) -> dict[str, dict[str, str]]:
    """The sources table: ``key``, ``title``, ``short``, ``area``, ``phenotype_rows``, ``rows_formalized``.

    A source without a line gets its key as title. A table line for a source without records is an error.
    """

    rows: dict[str, dict[str, str]] = {}
    if table is not None and table.exists():
        with table.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle, delimiter="\t"):
                if row.get("key"):
                    rows[row["key"]] = row
        extra = sorted(set(rows) - set(keys))
        if extra:
            raise InputError(f"{table.name} lists sources without an index file: {', '.join(extra)}")
    for key in keys:
        row = rows.setdefault(key, {"key": key})
        row.setdefault("title", key)
        row["title"] = row.get("title") or key
        row["short"] = row.get("short") or row["title"]
    return rows


class Scan:
    """What one pass over the files learns: counts for the summary, terms used, per-record facts."""

    def __init__(self) -> None:
        self.records: Counter = Counter()  # source -> trait records
        self.status: dict[str, Counter] = defaultdict(Counter)
        self.pending: Counter = Counter()
        self.occurrences: Counter = Counter()
        self.growth: Counter = Counter()
        self.used: set[str] = set()  # OBO IRIs used as objects of the data
        self.facts: dict[str, dict] = {}  # record -> bearer, quality, attribute, ... (index graphs only)
        self.taxa: set[str] = set()
        self.with_wfo: set[str] = set()
        self.with_ipni: set[str] = set()
        self.families: set[str] = set()
        self.name_sources: dict[str, set[str]] = defaultdict(set)  # taxon key -> source keys
        self.merged = 0
        self.conflicts: Counter = Counter()
        self.problems: list[str] = []
        self.typed_records: set[str] = set()  # subjects typed fb:TraitRecord
        self.props: dict[str, set[str]] = defaultdict(set)  # record -> predicates it has (index graphs)
        self.taxon_of: dict[str, str] = {}
        self.source_of: dict[str, tuple[str, str]] = {}  # record -> (source IRI it names, key of its file)

    def quad(self, graph: str, kind: str, s, p, o) -> None:
        """Take one quad of a graph: count it, note the terms it uses, and collect what the record checks need."""

        pred = p.value
        subject = s.value if isinstance(s, ox.NamedNode) else None
        if isinstance(o, ox.NamedNode):
            if pred.startswith(FB) and kind in {"index", "merged"} and o.value.startswith(OBO) \
                    and not o.value.startswith(OBO + "ECO_"):
                self.used.add(o.value)  # a term of a record; the evidence class is described separately
            if FORBIDDEN_IRI.search(o.value):
                self.problems.append(f"{graph}: IRI {o.value[:80]}")
        if isinstance(o, ox.Literal) and FORBIDDEN_LITERAL.search(o.value):
            self.problems.append(f"{graph}: a literal that looks like a local path or a secret: {o.value[:60]!r}")
        source = graph.split("/")[0] if kind in {"index", "places"} else ""
        if pred == RDF_TYPE and isinstance(o, ox.NamedNode):
            if o.value == FB + "TraitRecord":
                self.records[source] += 1
                self.typed_records.add(subject)
            elif o.value == FB + "PendingStatement":
                self.pending[source] += 1
            elif o.value == FB + "Occurrence":
                self.occurrences[source] += 1
            elif o.value == FB + "GrowthTrait":
                self.growth[source] += 1
            elif o.value == FB + "Taxon" and kind == "taxa":
                self.taxa.add(subject)
            elif o.value == FB + "MergedTrait":
                self.merged += 1
        elif kind == "index" and subject:
            self.props[subject].add(pred)
            if pred == FB + "taxon":
                self.taxon_of[subject] = o.value
            elif pred == FB + "source":
                self.source_of[subject] = (o.value, source)
            if pred == FB + "status":
                self.status[source][o.value] += 1
            fact = self.facts.setdefault(subject, {})
            if pred in (FB + "bearer", FB + "attribute", FB + "fromValue"):
                fact[pred.removeprefix(FB)] = o.value
            elif pred == FB + "quality":
                fact.setdefault("qualities", []).append(o.value)
            elif pred in (FB + "organGroup", FB + "traitGroup", RDFS_LABEL):
                fact[pred.removeprefix(FB).removeprefix(RDFS_LABEL) or "label"] = True
        elif kind == "taxa" and subject:
            if pred == FB + "wfo":
                self.with_wfo.add(subject)
            elif pred == FB + "ipni" and subject.startswith(BASE + "taxon/") and "/taxon-name/" not in subject:
                self.with_ipni.add(subject)
            elif pred == FB + "family":
                self.families.add(o.value)
            elif pred == FB + "source" and "/taxon-name/" in subject:
                key = subject.split("/taxon-name/", 1)[1].rsplit("/", 2)[0]
                self.name_sources[key].add(o.value.rsplit("/", 1)[-1])
        elif kind == "conflicts" and pred == FB + "kind":
            self.conflicts[o.value] += 1


REQUIRED = ("taxon", "source", "bearer", "quality", "status", "text", "negated")


def check_records(scan: Scan) -> None:
    """Add to ``scan.problems`` what would keep a record from showing on the site: a missing property,
    a taxon that the ``taxa`` graph does not have, a source other than the one of its file."""

    missing: Counter = Counter()
    unknown_taxon: Counter = Counter()
    wrong_source: Counter = Counter()
    for record in scan.typed_records:
        for name in REQUIRED:
            if FB + name not in scan.props.get(record, ()):
                missing[name] += 1
        taxon = scan.taxon_of.get(record)
        if taxon and taxon not in scan.taxa:
            unknown_taxon[taxon] += 1
        named, key = scan.source_of.get(record, ("", ""))
        if named and named != SOURCE + key:
            wrong_source[f"{named} in {key}-index"] += 1
    for name, n in sorted(missing.items()):
        scan.problems.append(f"{n} trait records have no fb:{name}")
    for taxon, n in unknown_taxon.most_common(5):
        scan.problems.append(f"{n} trait records name the taxon {taxon}, which the taxa file does not describe")
    for text, n in wrong_source.most_common(5):
        scan.problems.append(f"{n} trait records name the source {text}; expected {SOURCE}<key of the file>")


def convert(name: str, path: Path, target: Path, scan: Scan) -> int:
    """Write the file as N-Triples; returns the number of triples."""

    kind = name.split("/")[-1] if "/" in name else name
    count = 0

    def triples():
        nonlocal count
        for quad in ox.parse(path=str(path), format=FORMATS[path.suffix]):
            count += 1
            scan.quad(name, kind, quad.subject, quad.predicate, quad.object)
            yield ox.Triple(quad.subject, quad.predicate, quad.object)

    try:
        ox.serialize(triples(), output=str(target), format=ox.RdfFormat.N_TRIPLES)
    except SyntaxError as exc:
        raise InputError(f"{path.name}: {exc}") from exc
    return count


def derived_triples(scan: Scan, vocab: Vocabulary) -> dict[str, list[tuple[str, str, object]]]:
    """Triples the index graphs lack: group of the plant part, group of the trait, label."""

    out: dict[str, list] = defaultdict(list)
    for record, fact in scan.facts.items():
        if "bearer" not in fact:
            continue  # not a trait record (an alternative or a growth trait)
        bearer = fact["bearer"]
        values = [fact["fromValue"]] if fact.get("fromValue") else sorted(fact.get("qualities", []))
        quality = values[0] if values else ""
        if not quality:
            continue
        if not fact.get("organGroup"):
            out[record].append((record, FB + "organGroup", ox.NamedNode(FB + "organ-" + vocab.organ_group(bearer))))
        if not fact.get("traitGroup"):
            group = vocab.trait_group(quality, fact.get("attribute", ""))
            out[record].append((record, FB + "traitGroup", ox.NamedNode(FB + "trait-" + group)))
        if not fact.get("label"):
            out[record].append((record, RDFS_LABEL, ox.Literal(f"{vocab.label(bearer)} {vocab.label(quality)}")))
    return out


def vocab_graph(scan: Scan, vocab: Vocabulary, sources: dict[str, dict[str, str]]) -> tuple[list[ox.Triple], list[str]]:
    """The ``vocab`` graph: terms with label, synonyms and group; the groups; the sources.

    Also returns the terms for which the given ontologies have no label (their label is the CURIE).
    """

    def lit(text: str, lang: str | None = None) -> ox.Literal:
        return ox.Literal(text, language=lang) if lang else ox.Literal(text)

    skos_alt = "http://www.w3.org/2004/02/skos/core#altLabel"
    dcterms_title = "http://purl.org/dc/terms/title"
    triples: list[ox.Triple] = []

    def add(s: str, p: str, o) -> None:
        triples.append(ox.Triple(ox.NamedNode(s), ox.NamedNode(p), o))

    unlabelled = []
    for term_iri in sorted(scan.used):
        term = curie(term_iri)
        local = term.replace(":", "_")
        if term.startswith("UO:"):
            add(term_iri, RDFS_LABEL, lit(UO_NAMES.get(local, term)))
            add(term_iri, FB + "symbol", lit(UO_SYMBOLS.get(local, "")))
            add(term_iri, FB + "curie", lit(term))
            continue
        label = vocab.label(term)
        if label == term:
            unlabelled.append(term)
        add(term_iri, RDFS_LABEL, lit(label))
        for name in vocab.other_names(term):  # for the search by label or synonym
            add(term_iri, skos_alt, lit(name))
        add(term_iri, FB + "curie", lit(term))
        if term.startswith("PO:") or vocab.organ_group(term) != "other" and term.startswith("FLOPO:"):
            add(term_iri, FB + "organGroup", ox.NamedNode(FB + "organ-" + vocab.organ_group(term)))
        if term.startswith(("PATO:", "FLOPO:098")):
            add(term_iri, FB + "traitGroup", ox.NamedNode(FB + "trait-" + vocab.trait_group(term)))
    add(EVIDENCE, RDFS_LABEL, lit("author statement used in automatic assertion"))
    add(EVIDENCE, FB + "curie", lit("ECO:0007319"))
    for kind, groups in (("organ", ORGAN_GROUPS), ("trait", TRAIT_GROUPS)):
        for order, (key, label, _roots) in enumerate([*groups, ("other", "Other parts" if kind == "organ" else "Other qualities", [])]):
            node = FB + f"{kind}-{key}"
            add(node, RDF_TYPE, ox.NamedNode(FB + ("OrganGroup" if kind == "organ" else "TraitGroup")))
            add(node, RDFS_LABEL, lit(label))
            add(node, FB + "order", ox.Literal(str(order), datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#integer")))
    for key, row in sources.items():
        node = SOURCE + key
        add(node, RDF_TYPE, ox.NamedNode(FB + "Source"))
        add(node, dcterms_title, lit(row["title"]))
        add(node, RDFS_LABEL, lit(row["short"]))
    return triples, unlabelled


def _int(value: str | None) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except ValueError:
        raise InputError(f"not a whole number in the sources table: {value!r}") from None


def summary(scan: Scan, sources: dict[str, dict[str, str]]) -> dict:
    """``summary.json``: counts per source and for the taxa, as the pages of the site read them."""

    out: dict = {}
    for key, row in sources.items():
        counts = {"assertions": scan.records[key]}
        for status, n in sorted(scan.status[key].items()):
            counts[f"gate_{status}"] = n
        counts["pending"] = scan.pending[key]
        counts["occurrences"] = scan.occurrences[key]
        if scan.growth[key]:
            counts["growth_traits"] = scan.growth[key]
        # statements the source gave and statements that became records; without the figures of the
        # sources table, the records and the statements not yet annotated stand for them
        counts["rows_formalized"] = _int(row.get("rows_formalized")) if _int(row.get("rows_formalized")) is not None else scan.records[key]
        counts["phenotype_rows"] = _int(row.get("phenotype_rows")) if _int(row.get("phenotype_rows")) is not None else scan.records[key] + scan.pending[key]
        out[key] = counts
    out["merged_ranges"] = scan.merged
    out["conflicts"] = dict(scan.conflicts)
    keys = list(sources)
    out["taxa"] = {
        "taxa": len(scan.taxa),
        "with_wfo": len(scan.with_wfo),
        "with_ipni": len(scan.with_ipni),
        "families": len(scan.families),
        "per_source": {k: sum(k in members for members in scan.name_sources.values()) for k in keys},
        "in_all_sources": sum(set(keys) <= members for members in scan.name_sources.values()),
    }
    return out


def build(input_dir: Path, out: Path, po: Path, pato: Path, flopo_terms: Path | None = None,
          ontology: Path | None = None, patterns: Path | None = None, sources_table: Path | None = None,
          allow_problems: bool = False) -> dict:
    """Build a data directory from an input directory; returns the summary."""

    files = discover(input_dir)
    keys = sorted({name.split("/")[0] for name in files if name.endswith("/index")})
    sources = read_sources(sources_table or input_dir / "sources.tsv", keys)
    rdf = out / "rdf"
    if rdf.exists():
        shutil.rmtree(rdf)
    rdf.mkdir(parents=True)
    scan = Scan()
    written: dict[str, Path] = {}
    counts: dict[str, int] = {}
    for name, path in files.items():
        target = rdf / (name.replace("/", "-") + ".nt")
        counts[name] = convert(name, path, target, scan)
        written[name] = target
    check_records(scan)
    if scan.problems and not allow_problems:
        shown = "\n  ".join(scan.problems[:10])
        raise InputError(f"the input has {len(scan.problems)} problems:\n  {shown}\n(--allow-problems builds anyway)")

    vocab = Vocabulary(po, pato, flopo_terms)
    # what the index graphs lack (groups, labels) is appended to the converted files
    extra = derived_triples(scan, vocab)
    if extra:
        _append_derived(written, extra)
    vocab_triples, unlabelled = vocab_graph(scan, vocab, sources)
    vocab_file = rdf / "vocab.nt"
    ox.serialize(vocab_triples, output=str(vocab_file), format=ox.RdfFormat.N_TRIPLES)
    written["vocab"] = vocab_file
    counts["vocab"] = len(vocab_triples)

    if ontology is not None:
        copied = rdf / ("flopo" + ontology.suffix)
        shutil.copy2(ontology, copied)
        written["flopo"] = copied

    def order(name: str):
        if name in SHARED_ORDER:
            return (1, SHARED_ORDER.index(name), "")
        if name == "flopo":
            return (2, 0, "")
        return (0, 0, name)

    manifest = {name: {"graph": GRAPH + name, "file": str(written[name].relative_to(out))} for name in sorted(written, key=order)}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    result = summary(scan, sources)
    result["unlabelled_terms"] = sorted(unlabelled)
    (out / "summary.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    table = sources_table or input_dir / "sources.tsv"
    if table.exists():  # the map page reads the area of each source from here
        shutil.copy2(table, out / "sources.tsv")
    else:
        (out / "sources.tsv").write_text("key\ttitle\n" + "".join(f"{k}\t{r['title']}\n" for k, r in sources.items()),
                                         encoding="utf-8")
    from flopo_atlas.attributes import build as attribute_table

    (out / "attributes.json").write_text(
        json.dumps(attribute_table(pato, flopo_terms), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if patterns is not None:
        try:
            json.loads(patterns.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise InputError(f"{patterns.name} is not JSON: {exc}") from exc
        shutil.copy2(patterns, out / "patterns.json")
    return result


def _append_derived(written: dict[str, Path], extra: dict) -> None:
    """Append the derived triples to the N-Triples file of the index graph that holds the record."""

    owner: dict[str, str] = {}
    marker = " <" + FB + "bearer> "
    for name, target in written.items():
        if name.endswith("/index"):
            with target.open(encoding="utf-8") as handle:
                for line in handle:
                    if line.startswith("<") and marker in line:
                        owner[line.split(">", 1)[0][1:]] = name
    handles: dict[str, object] = {}
    try:
        for record, triples in extra.items():
            name = owner.get(record)
            if name is None:
                continue
            if name not in handles:
                handles[name] = written[name].open("ab")
            ox.serialize([ox.Triple(ox.NamedNode(s), ox.NamedNode(p), o) for s, p, o in triples],
                         output=handles[name], format=ox.RdfFormat.N_TRIPLES)
    finally:
        for handle in handles.values():
            handle.close()


def main(argv: list[str] | None = None) -> None:
    """Command line of ``flopo-atlas build``."""

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, required=True, help="directory of the checked RDF files")
    parser.add_argument("--out", type=Path, required=True, help="data directory to write")
    parser.add_argument("--po", type=Path, required=True, help="Plant Ontology in OBO format")
    parser.add_argument("--pato", type=Path, required=True, help="PATO in OBO format")
    parser.add_argument("--flopo-terms", type=Path, help="FLOPO terms table (see `flopo-atlas terms`)")
    parser.add_argument("--ontology", type=Path, help="FLOPO release (RDF/XML or Turtle), loaded as the graph 'flopo'")
    parser.add_argument("--patterns", type=Path, help="patterns.json for the Patterns page")
    parser.add_argument("--sources", type=Path, help="sources table (default: sources.tsv in the input directory)")
    parser.add_argument("--allow-problems", action="store_true", help="build although the input checks found problems")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    result = build(args.input, args.out, args.po, args.pato, args.flopo_terms, args.ontology, args.patterns,
                   args.sources, args.allow_problems)
    print(json.dumps({k: v for k, v in result.items() if k != "unlabelled_terms"}, indent=1))
    if result["unlabelled_terms"]:
        print(f"warning: {len(result['unlabelled_terms'])} terms have no label in the given ontologies: "
              + ", ".join(result["unlabelled_terms"][:10]), file=sys.stderr)


if __name__ == "__main__":
    main()
