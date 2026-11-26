"""From a data directory to a running site: release, downloads, description, checks, server."""

from __future__ import annotations

import gzip
import json
import threading
import urllib.parse
import urllib.request

import pytest

from conftest import read_json
from flopo_atlas import checks, server

LOCAL = "/hom" + "e/someone"  # the start of a path on somebody's machine


def _fetch(base: str, path: str, accept: str = "") -> tuple[int, dict, bytes]:
    request = urllib.request.Request(base + path, headers={"Accept": accept} if accept else {})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


@pytest.fixture(scope="module")
def site(example_release):
    """The release served on a free local port; stopped when the tests of this module are done."""

    store = server.open_store(release=example_release)
    httpd = server.make_server(store, example_release / "web", None, port=0, release=example_release)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_port}/"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=10)


def _select(base: str, query: str) -> list[dict]:
    status, _, body = _fetch(base, "sparql?" + urllib.parse.urlencode({"query": query}), "application/sparql-results+json")
    assert status == 200
    return [{k: v["value"] for k, v in b.items()} for b in json.loads(body)["results"]["bindings"]]


def test_release_has_rdf_web_files_downloads_and_description(example_release):
    meta = read_json(example_release / "release.json")
    assert meta["stamp"] == "20260101-1200" and len(meta["graphs"]) == 8
    assert all(not g["source"].startswith("/") for g in meta["graphs"])  # no path of the builder's machine
    web = example_release / "web"
    for name in ("index.html", "app.js", "summary.json", "places.json", "taxa.json", "country-taxa.json", "attributes.json",
                 "patterns.json", "downloads.json", "void.ttl", "dataset.jsonld", "versions.json", "data/countries.geojson"):
        assert (web / name).is_file(), name
    taxa = read_json(web / "taxa.json")
    assert [row[1] for row in taxa["taxa"]][:2] == ["Demoplanta alba", "Demoplanta spinosa"]
    assert taxa["sources"] == ["demo-a", "demo-b"]
    assert {row[1]: row[4] for row in taxa["taxa"]}["Florula exemplaris"] == 11  # trait records, both floras
    places = read_json(web / "places.json")
    assert places["countries"]["KEN"]["taxa"] == 2 and places["countries"]["TZA"]["taxa"] == 1
    assert "dataset-jsonld" in (web / "index.html").read_text()
    listing = read_json(example_release / "downloads" / "downloads.json")
    assert listing == read_json(web / "downloads.json")
    names = {f["path"] for f in listing["files"]}
    assert {"tsv/traits-all.tsv.gz", "tsv/terms.tsv.gz", "rdf/plain-records.nt.gz"} <= names
    with gzip.open(example_release / "downloads" / "tsv" / "traits-all.tsv.gz", "rt", encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    assert len(lines) == 1 + 26 and lines[0].startswith("record\tsource\ttaxon")


def test_preflight_checks_pass_on_the_example(example_release):
    report = checks.Report(None, "preflight")
    checks.preflight(example_release, None, report)
    failed = [r for r in report.results if r["status"] == "fail"]
    assert not failed
    assert {r["id"] for r in report.results} >= {"C2", "C3a", "C3b", "C4a", "C4b"}


def test_preflight_finds_a_changed_file(example_release, tmp_path):
    import shutil

    copy = tmp_path / "copy"
    shutil.copytree(example_release, copy)
    target = copy / "rdf" / "06-taxa.nq"
    target.write_text(target.read_text() + f'<http://x/a> <http://x/b> "{LOCAL}/secret" <http://g> .\n')
    report = checks.Report(None, "preflight")
    checks.preflight(copy, None, report)
    failed = {r["id"] for r in report.results if r["status"] == "fail"}
    assert {"C3a", "C3b", "C2"} <= failed


def test_smoke_checks_pass_against_the_local_server(site, example_release):
    report = checks.Report(None, "smoke")
    checks.smoke(site, example_release, report, review_service=False)
    failed = [(r["id"], r["detail"]) for r in report.results if r["status"] == "fail"]
    assert not failed, failed
    assert {"C13a", "C13d", "C14", "C15d", "C16a", "C16c", "C17"} <= {r["id"] for r in report.results}


def test_the_queries_of_the_overview_answer(site, example_release):
    rows = _select(site, "PREFIX fb: <http://phenomebrowser.net/flopo/browse#> "
                         "SELECT ?og (COUNT(DISTINCT ?t) AS ?n) WHERE { ?r a fb:TraitRecord ; fb:organGroup ?og ; fb:taxon ?t } GROUP BY ?og")
    counts = {r["og"].rsplit("#", 1)[1]: int(r["n"]) for r in rows}
    assert counts["organ-leaf"] == 5 and counts["organ-flower"] == 4
    # every example query of the Query page runs (the page lists them in app.js)
    import re

    text = (example_release / "web" / "app.js").read_text(encoding="utf-8")
    start = text.index("const EXAMPLES = {")
    block = text[start:text.index("\n};", start)]
    queries = re.findall(r"`(PREFIX fb: <\$\{FB\}>.*?)`", block, flags=re.S)
    assert len(queries) >= 5
    for query in queries:
        _select(site, query.replace("${FB}", "http://phenomebrowser.net/flopo/browse#"))


def test_data_iris_answer_people_and_programs(site):
    status, headers, body = _fetch(site, "taxon/example-florula-minor", "text/turtle")
    assert status == 200 and b"Florula minor" in body
    opener = urllib.request.build_opener(type("N", (urllib.request.HTTPRedirectHandler,), {"redirect_request": lambda *a, **k: None}))
    with pytest.raises(urllib.error.HTTPError) as caught:
        opener.open(urllib.request.Request(site + "taxon/example-florula-minor", headers={"Accept": "text/html"}))
    assert caught.value.code == 303 and caught.value.headers["Location"] == "/#/taxon/example-florula-minor"
    assert _fetch(site, "taxon/nonesuch", "text/turtle")[0] == 200  # unknown paths fall back to the page


def test_dev_server_serves_downloads_and_describes_the_dataset(site, example_release):
    status, headers, body = _fetch(site, "downloads/README.txt")
    assert status == 200 and b"FLOPO Trait Atlas: data downloads" in body and b"CC0 1.0 Universal" in body
    status, headers, body = _fetch(site, "dataset", "text/turtle")
    assert status == 200 and "turtle" in headers["Content-Type"] and b"hasCurrentVersion" in body
    assert headers["X-Atlas-Release"] == "20260101-1200"


def test_precompute_stores_the_answers_of_the_site_wide_queries(site, example_release, tmp_path):
    from flopo_atlas import precompute

    web = tmp_path / "web"
    web.mkdir()
    (web / "precomputed-queries.json").write_text((example_release / "web" / "precomputed-queries.json").read_text())
    precompute.main([site + "sparql", str(web)])
    rows = json.loads((web / "precomputed" / "atlas.json").read_text())
    assert rows and {"og", "tg", "taxa", "n"} <= set(rows[0])

