"""Serve the atlas for local use: a SPARQL endpoint plus the browser.

    flopo-atlas serve --release RELEASE_DIR      # http://127.0.0.1:8777/
    flopo-atlas serve --data DATA_DIR            # the data of a build, with the browser files of the package

An in-memory Oxigraph store is loaded from the files of the release (N-Quads, each graph under its
own name) or from the files listed in ``manifest.json`` of a data directory. Queries see the union
of all graphs as their default graph. This is the development server: it has no limits on the
query rate and no vote service. The deployment uses QLever behind nginx (``docs/deployment.md``).

Endpoints
    GET/POST /sparql   SPARQL 1.1 query (``query`` parameter or ``application/sparql-query`` body);
                       results as SPARQL JSON, or CSV/TSV/XML by ``Accept`` or ``format``.
    GET /summary.json  build summary (coverage per source).
    GET /*             static files of the browser.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import re
import shutil
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

import pyoxigraph as ox

mimetypes.add_type("text/turtle", ".ttl")
mimetypes.add_type("application/ld+json", ".jsonld")
mimetypes.add_type("application/geo+json", ".geojson")

DATA_NS = "http://phenomebrowser.net/flopo/"  # the identifier space of the data
RDF_TYPES = ("text/turtle", "application/n-triples")

WEB = Path(__file__).with_name("web")  # the browser files of the package
FORMATS = {
    "json": (ox.QueryResultsFormat.JSON, "application/sparql-results+json"),
    "csv": (ox.QueryResultsFormat.CSV, "text/csv"),
    "tsv": (ox.QueryResultsFormat.TSV, "text/tab-separated-values"),
    "xml": (ox.QueryResultsFormat.XML, "application/sparql-results+xml"),
}
GRAPH_FORMATS = {
    "text/turtle": ox.RdfFormat.TURTLE,
    "application/n-triples": ox.RdfFormat.N_TRIPLES,
}
PREFIXES = {
    "fb": "http://phenomebrowser.net/flopo/browse#",
    "flopoann": "http://phenomebrowser.net/flopo/annotation/",
    "obo": "http://purl.obolibrary.org/obo/",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "owl": "http://www.w3.org/2002/07/owl#",
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "dcterms": "http://purl.org/dc/terms/",
    "sio": "http://semanticscience.org/resource/",
    "prov": "http://www.w3.org/ns/prov#",
    "dwc": "http://rs.tdwg.org/dwc/terms/",
    "geo": "http://www.opengis.net/ont/geosparql#",
}


def inputs(data: Path) -> list[tuple[str, Path]]:
    """``(graph IRI, file)`` for every graph in ``manifest.json`` of a data directory."""

    manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    return [(entry["graph"], data / entry["file"]) for entry in manifest.values()]


def _fingerprint(items: list[tuple[str, Path]]) -> str:
    h = hashlib.sha256()
    for graph, path in sorted(items):
        stat = path.stat()
        h.update(f"{graph}\t{path.name}\t{stat.st_size}\t{stat.st_mtime_ns}\n".encode())
    return h.hexdigest()


def open_store(data: Path | None = None, release: Path | None = None, store_dir: Path | None = None) -> ox.Store:
    """Load the graphs of a data directory or a release into an Oxigraph store.

    With ``store_dir`` the store is kept on disk and reloaded only when the files change.
    """

    if release is not None:
        meta = json.loads((release / "release.json").read_text(encoding="utf-8"))
        items = [(g["graph"], release / g["file"]) for g in meta["graphs"]]
    elif data is not None:
        items = inputs(data)
    else:
        raise ValueError("give a data directory or a release")
    stamp = None
    if store_dir is not None:
        fingerprint = _fingerprint(items)
        stamp = store_dir.with_name(store_dir.name + ".fingerprint")
        if store_dir.exists() and stamp.exists() and stamp.read_text() == fingerprint:
            return ox.Store(str(store_dir))
        if store_dir.exists():
            shutil.rmtree(store_dir)
    store = ox.Store(str(store_dir)) if store_dir is not None else ox.Store()
    for graph, path in items:
        started = time.time()
        if release is not None:  # N-Quads: the graph names are in the file
            store.load(path=str(path), format=ox.RdfFormat.N_QUADS, lenient=True)
        else:
            fmt = ox.RdfFormat.RDF_XML if path.suffix == ".owl" else None
            # load(), not bulk_load(): bulk loading parses files in parallel chunks and does not keep
            # blank-node labels consistent across chunks, which breaks the OWL class expressions.
            store.load(path=str(path), format=fmt, to_graph=ox.NamedNode(graph), lenient=True)
        print(f"loaded {path.name} into <{graph}> in {time.time() - started:.1f}s", file=sys.stderr)
    if store_dir is not None:
        store.optimize()
        stamp.write_text(fingerprint)
    return store


class Handler(BaseHTTPRequestHandler):
    """Answers SPARQL, data IRIs and static files from an Oxigraph store."""

    store: ox.Store
    web: Path
    data: Path | None = None
    release: Path | None = None

    def log_message(self, fmt: str, *args) -> None:  # quieter log
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    def _send(self, status: int, body: bytes, content_type: str, location: str = "") -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        if location:
            self.send_header("Location", location)
        if self.release is not None:
            self.send_header("X-Atlas-Release", self.release.name)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _wants_rdf(self) -> bool:
        accept = self.headers.get("Accept", "")
        return any(media in accept for media in RDF_TYPES)

    def _dereference(self, path: str) -> bool:
        """Data IRIs and the dataset address, as the deployment answers them: RDF to a program that
        asks for it, a redirect to the browser otherwise. False when the path is none of these."""

        if re.fullmatch(r"/(dataset|release/[0-9]+-[0-9]+)", path):
            if self._wants_rdf() and (self.web / "void.ttl").is_file():
                self._file(self.web / "void.ttl")
            else:
                self._send(303, b"", "text/plain", "/#/downloads")
            return True
        if not re.fullmatch(r"/[a-z-]+/[A-Za-z0-9._~/-]+", path):
            return False
        iri = DATA_NS + path.lstrip("/")
        if not any(True for _ in self.store.quads_for_pattern(ox.NamedNode(iri), None, None, None)):
            return False
        if self._wants_rdf():
            self._send(200, self._describe(iri), "text/turtle; charset=utf-8")
        elif path.startswith("/taxon/"):
            self._send(303, b"", "text/plain", "/#/taxon/" + path.split("/", 2)[2])
        else:
            self._send(303, b"", "text/plain", "/#/query?describe=" + quote(iri, safe=""))
        return True

    def do_GET(self) -> None:
        url = urlparse(self.path)
        if url.path == "/sparql":
            params = parse_qs(url.query)
            if "query" not in params:
                return self._send(400, b"missing query parameter", "text/plain")
            return self._query(params["query"][0], params.get("format", [""])[0])
        if url.path in {"/summary.json", "/inaturalist.json", "/places.json", "/taxa.json", "/country-taxa.json",
                        "/patterns.json", "/attributes.json"} and self.data is not None:
            path = self.data / url.path.lstrip("/")  # a data directory has these files beside the manifest
            if path.is_file():
                return self._file(path)
            if url.path == "/inaturalist.json":
                return self._send(200, b'{"taxa":{}}', "application/json")
        if url.path.startswith("/downloads/") and self.release is not None:
            return self._file(self.release / url.path.lstrip("/"))
        path = (self.web / url.path.lstrip("/")).resolve()
        if not path.is_file() and self._dereference(url.path):
            return None
        if url.path in {"", "/"} or not path.is_file():
            path = self.web / "index.html"  # client-side routes
        if self.web.resolve() not in path.resolve().parents and path != self.web / "index.html":
            return self._send(404, b"not found", "text/plain")
        return self._file(path)

    do_HEAD = do_GET

    def do_POST(self) -> None:
        url = urlparse(self.path)
        if url.path != "/sparql":
            return self._send(404, b"not found", "text/plain")
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8")
        ctype = self.headers.get("Content-Type", "")
        if ctype.startswith("application/sparql-query"):
            query = body
        else:
            query = parse_qs(body).get("query", [""])[0]
        return self._query(query, parse_qs(url.query).get("format", [""])[0])

    def _file(self, path: Path) -> None:
        if not path.is_file():
            return self._send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in {"application/javascript", "application/json"}:
            ctype += "; charset=utf-8"
        self._send(200, path.read_bytes(), ctype)

    def _describe(self, iri: str) -> bytes:
        """Concise bounded description: the resource's triples, following blank nodes."""

        from rdflib import BNode as RBNode, Graph as RGraph, Literal as RLiteral, URIRef as RURIRef

        def term(t):
            if isinstance(t, ox.NamedNode):
                return RURIRef(t.value)
            if isinstance(t, ox.BlankNode):
                return RBNode(t.value)
            datatype = RURIRef(t.datatype.value) if t.datatype and not t.language else None
            return RLiteral(t.value, lang=t.language, datatype=datatype)

        graph, todo, seen = RGraph(), [ox.NamedNode(iri)], set()
        graph.bind("obo", "http://purl.obolibrary.org/obo/")
        graph.bind("fb", PREFIXES["fb"])
        graph.bind("flopoann", PREFIXES["flopoann"])
        while todo:
            node = todo.pop()
            if node in seen:
                continue
            seen.add(node)
            for quad in self.store.quads_for_pattern(node, None, None, None):
                graph.add((term(quad.subject), term(quad.predicate), term(quad.object)))
                if isinstance(quad.object, ox.BlankNode):
                    todo.append(quad.object)
        return graph.serialize(format="turtle").encode("utf-8")

    def _query(self, query: str, fmt: str) -> None:
        accept = self.headers.get("Accept", "")
        single = re.fullmatch(r"\s*DESCRIBE\s+<([^>\s]+)>\s*", query, re.IGNORECASE)
        if single:
            return self._send(200, self._describe(single.group(1)), "text/turtle; charset=utf-8")
        try:
            result = self.store.query(query, use_default_graph_as_union=True, prefixes=PREFIXES)
        except SyntaxError as exc:
            return self._send(400, f"SPARQL syntax error: {exc}".encode(), "text/plain; charset=utf-8")
        except Exception as exc:  # noqa: BLE001
            return self._send(500, f"query failed: {exc}".encode(), "text/plain; charset=utf-8")
        if isinstance(result, ox.QueryTriples):
            for media, rdf_format in GRAPH_FORMATS.items():
                if media in accept:
                    break
            else:
                media, rdf_format = "text/turtle", ox.RdfFormat.TURTLE
            return self._send(200, result.serialize(format=rdf_format), media + "; charset=utf-8")
        key = fmt or next((k for k, (_f, m) in FORMATS.items() if m in accept or f"text/{k}" in accept), "json")
        results_format, media = FORMATS.get(key, FORMATS["json"])
        self._send(200, result.serialize(format=results_format), media + "; charset=utf-8")


def make_server(store: ox.Store, web: Path, data: Path | None, host: str = "127.0.0.1", port: int = 8777,
                release: Path | None = None) -> ThreadingHTTPServer:
    """A server over ``store``; ``port`` 0 takes a free port (``server.server_port`` says which)."""

    handler = type("AtlasHandler", (Handler,), {"store": store, "web": web, "data": data, "release": release})
    return ThreadingHTTPServer((host, port), handler)


def main(argv: list[str] | None = None) -> None:
    """Command line of ``flopo-atlas serve``."""

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8777)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--release", type=Path, help="a release directory made by `flopo-atlas release`")
    source.add_argument("--data", type=Path, help="a data directory made by `flopo-atlas build`")
    parser.add_argument("--web", type=Path, default=None, help="browser files (default: those of the package)")
    parser.add_argument("--store", type=Path, help="keep the store on disk in this directory")
    args = parser.parse_args(argv)
    store = open_store(args.data, args.release, args.store)
    web = args.web or (args.release / "web" if args.release else WEB)
    server = make_server(store, web, args.data, args.host, args.port, args.release)
    print(f"FLOPO trait atlas on http://{args.host}:{server.server_port}/", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
