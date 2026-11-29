"""Build a self-contained, deployable release of the atlas from the data of a build.

    flopo-atlas release --data DATA_DIR --out RELEASES_DIR [--stamp 20260101-1200]

Writes ``RELEASES_DIR/<stamp>/`` with

- ``rdf/<name>.nq``: every graph of ``manifest.json`` as N-Quads in its named graph. Blank-node
  labels are prefixed per input file, so labels that two files happen to share stay distinct in
  the index;
- ``web/``: the browser, ``summary.json``, and the files made from the RDF (``places.json``,
  ``taxa.json``, ``country-taxa.json``, ``attributes.json``, ``patterns.json``);
- ``downloads/``: the bulk downloads, written afterwards by ``flopo-atlas downloads``;
- ``release.json``: git commit, triple count and SHA-256 per graph, which the checks compare
  against the loaded endpoint.

The QLever index of a deployment is built from ``rdf/`` (``docs/deployment.md``).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pyoxigraph as ox

from flopo_atlas.server import WEB, inputs


def _git(*args: str) -> str:
    """Output of a git command in the directory of this package; empty when it is not a git checkout."""

    try:
        return subprocess.run(["git", *args], capture_output=True, text=True, check=False,
                              cwd=Path(__file__).parent).stdout.strip()
    except OSError:
        return ""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def export_graph(source: Path, graph: str, target: Path, tag: str) -> int:
    """Write ``source`` into ``graph`` as N-Quads; returns the number of triples."""

    fmt = ox.RdfFormat.RDF_XML if source.suffix == ".owl" else ox.RdfFormat.from_extension(source.suffix.lstrip("."))
    name = ox.NamedNode(graph)
    count = 0

    def term(t):
        return ox.BlankNode(f"{tag}{t.value}") if isinstance(t, ox.BlankNode) else t

    def quads():
        nonlocal count
        for q in ox.parse(path=str(source), format=fmt, lenient=True):
            count += 1
            yield ox.Quad(term(q.subject), q.predicate, term(q.object), name)

    ox.serialize(quads(), output=str(target), format=ox.RdfFormat.N_QUADS)
    return count


def _places(release: Path, data: Path) -> None:
    """Generated web files: places.json (Map), taxa.json and country-taxa.json (Taxa, Map), and the
    attribute table (Compare) and pattern pages (Patterns) that the build stored in ``data``."""

    from flopo_atlas.places import aggregate
    from flopo_atlas.taxa_index import write

    places = aggregate(data / "rdf")
    country_taxa = places.pop("_taxa")
    (release / "web" / "places.json").write_text(
        json.dumps(places, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    write(data / "rdf", release / "web", country_taxa)  # taxa.json and country-taxa.json
    for name, empty in (("patterns.json", "{}"), ("attributes.json", '{"of":{},"label":{}}')):
        source = data / name
        if source.exists():
            shutil.copy2(source, release / "web" / name)
        else:
            (release / "web" / name).write_text(empty + "\n", encoding="utf-8")


def _photomap(release: Path, data: Path) -> None:
    """Photo-trait maps of the Photo traits page (``data/photomap``: TRAIT/index, world, g/GENUS, f/FAMILY, fine/TRAIT/...,
    gzip-compressed, built from iNaturalist photographs with FLOPOVision), hard-linked into web/photomap/."""

    src = data / "photomap"
    if not src.is_dir():
        return
    for source in src.rglob("*"):
        target = release / "web" / "photomap" / source.relative_to(src)
        if source.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(source, target)
        except OSError:
            shutil.copy2(source, target)


def build(stamp: str, out: Path, data: Path, web: Path = WEB) -> Path:
    """Make the release ``stamp`` from a data directory; returns its path. The stamp must be new."""

    release = out / stamp
    if release.exists():
        raise SystemExit(f"{release} exists; choose another stamp")
    (release / "rdf").mkdir(parents=True)
    graphs = []
    for i, (graph, source) in enumerate(inputs(data)):
        started = time.time()
        target = release / "rdf" / f"{i:02d}-{graph.rstrip('/').rsplit('/graph/', 1)[-1].replace('/', '-')}.nq"
        triples = export_graph(source, graph, target, tag=f"g{i}x")
        graphs.append({"graph": graph, "source": source.name, "file": f"rdf/{target.name}", "triples": triples,
                       "sha256": _sha256(target)})
        print(f"{graph}: {triples} triples ({time.time() - started:.1f}s)", file=sys.stderr)
    shutil.copytree(web, release / "web")
    shutil.copy2(data / "summary.json", release / "web" / "summary.json")
    _places(release, data)
    _photomap(release, data)
    inat = data / "inaturalist.json"
    if inat.exists():
        shutil.copy2(inat, release / "web" / "inaturalist.json")
    else:
        (release / "web" / "inaturalist.json").write_text('{"taxa":{}}\n')
    meta = {
        "stamp": stamp,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "commit": _git("rev-parse", "HEAD"),
        "dirty": bool(_git("status", "--porcelain", "--untracked-files=no")),
        "triples": sum(g["triples"] for g in graphs),
        "graphs": graphs,
        "inaturalist_sha256": _sha256(release / "web" / "inaturalist.json"),
    }
    for target in (release / "release.json", release / "web" / "release.json"):
        target.write_text(json.dumps(meta, indent=1) + "\n")
    return release


def build_web(stamp: str, base: Path, out: Path, data: Path, web: Path = WEB) -> Path:
    """Stage new website assets against an immutable, previously checked RDF release.

    Reuse its graph files and index; the deployment may keep its existing QLever process.
    Copy its summary too, so unshipped flora data cannot leak into displayed coverage.
    """
    release = out / stamp
    if release.exists():
        raise SystemExit(f"{release} exists; choose another stamp")
    meta = json.loads((base / "release.json").read_text())
    (release / "rdf").mkdir(parents=True)
    for graph in meta["graphs"]:
        source, target = base / graph["file"], release / graph["file"]
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(source, target)
        except OSError:
            shutil.copy2(source, target)
    if (base / "index").exists():
        (release / "index").symlink_to((base / "index").resolve(), target_is_directory=True)
    if (base / "downloads" / "downloads.json").exists():  # the same RDF: the same download files
        for source in (base / "downloads").rglob("*"):
            target = release / "downloads" / source.relative_to(base / "downloads")
            if source.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.link(source, target)
            except OSError:
                shutil.copy2(source, target)
    shutil.copytree(web, release / "web")
    shutil.copy2(base / "web" / "summary.json", release / "web" / "summary.json")
    _places(release, base if (base / "rdf").is_dir() else data)
    _photomap(release, data)
    inat = data / "inaturalist.json"
    if inat.exists():
        shutil.copy2(inat, release / "web" / "inaturalist.json")
    else:
        (release / "web" / "inaturalist.json").write_text('{"taxa":{}}\n')
    meta.update({"stamp": stamp, "base_release": meta["stamp"], "base_commit": meta.get("commit"),
                 "commit": _git("rev-parse", "HEAD"),
                 "dirty": bool(_git("status", "--porcelain", "--untracked-files=no")),
                 "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "inaturalist_sha256": _sha256(release / "web" / "inaturalist.json")})
    for target in (release / "release.json", release / "web" / "release.json"):
        target.write_text(json.dumps(meta, indent=1) + "\n")
    return release


def main(argv: list[str] | None = None) -> None:
    """Command line of ``flopo-atlas release``."""

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, required=True, help="data directory made by `flopo-atlas build`")
    parser.add_argument("--stamp", default=datetime.now().strftime("%Y%m%d-%H%M"),
                        help="release name; it starts with the build time as YYYYMMDD-HHMM")
    parser.add_argument("--out", type=Path, required=True, help="directory that holds the releases")
    parser.add_argument("--base-release", type=Path, help="update website assets, preserving this release's RDF and summary")
    args = parser.parse_args(argv)
    if args.base_release:
        print(build_web(args.stamp, args.base_release, args.out, args.data))
    else:
        print(build(args.stamp, args.out, args.data))


if __name__ == "__main__":
    main()
