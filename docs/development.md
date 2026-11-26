# Development

## Set up and test

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
```

The tests need no network and no key.
They use `tmp_path` for all files. Set `TMPDIR` if your system temporary directory is not the place you want.
Two tests are skipped when a tool is missing: the nginx syntax test (needs `nginx`) and the browser helper test (needs `node`).

GitHub Actions runs the tests on Python 3.10 and 3.12 (`.github/workflows/tests.yml`).
They also pass on Python 3.13, which is what the repository was developed with.

### What the tests cover

| File | Covers |
|---|---|
| `tests/test_build.py` | The build on the example data: counts, manifest, derived groups and labels, vocabulary graph; every input error (unknown file name, missing files, local paths, syntax errors, records the site could not show, sources table). |
| `tests/test_site_pipeline.py` | A release from the example data; downloads and description; checks `preflight` and `smoke`; the local server on a free port (started and stopped by the test): queries of the pages, data IRIs, `precompute`. |
| `tests/test_parts.py` | `terms`, the vocabulary groups, places by country, the taxon index, the command line, and that the committed example files are what `make_example.py` writes. |
| `tests/test_atlas_deploy.py` | Result comparison between engines, N-Quads export, the sample for large releases, the downloads tables, the dataset description, the attribute table. |
| `tests/test_atlas_feedback.py` | The vote service: anonymous and named votes, limits, export, sign-in. |
| `tests/test_atlas_network.py` | The browser's request code in `app.js` (retry and cache), run with Node. |
| `tests/test_deploy_files.py` | The nginx template and the settings of the compose file. |
| `tests/test_repository.py` | No personal paths, e-mail addresses, keys or large files in the repository. |

Not covered by tests: the browser pages in a real browser (`check crawl`; it was run by hand), QLever (`check parity`), the container recipe, the sign-in with GitHub or ORCID against the real services, and `terms` on a full FLOPO release.
The vote service calls the sign-in providers only when a provider is configured; the tests replace those calls with fakes.

## Layout

```
src/flopo_atlas/
  cli.py          the command `flopo-atlas` and its subcommands
  build.py        input RDF -> data directory (checks, N-Triples, groups, vocab graph, summary)
  vocab.py        labels and groups of PO, PATO and FLOPO terms
  terms.py        FLOPO release in OWL -> terms table
  attributes.py   attribute of each PATO value (Compare page)
  release.py      data directory -> release (N-Quads, web files)
  places.py       taxa and place records by country (Map page)
  taxa_index.py   static taxon index (Taxa page)
  downloads.py    bulk downloads and their README; the one list of table columns
  metadata.py     VoID, DCAT, schema.org, CSV on the Web, CITATION.cff, LICENSE.txt, versions
  precompute.py   stored answers of the site-wide queries
  checks.py       preflight, smoke, crawl, parity
  server.py       local server: SPARQL (Oxigraph), files, data IRIs
  feedback.py     vote service (standard library)
  country_names.json   country names for the Map page
  web/            the browser: index.html, app.js, styles.css, data/countries.geojson, precomputed-queries.json
deploy/           docker-compose.yml, nginx template, index script, vote service image, proxy example
examples/         invented example data and the script that writes it
tests/
docs/
```

## Conventions

- Identifiers: the data IRIs, the `fb:` namespace and the graph names are constants in each module that needs them (`BASE`, `FB`, `GRAPH`). If you change one, change them all; `tests/` and the example data use them too.
- The browser has no build step. `app.js` is one file. Run `node --check src/flopo_atlas/web/app.js` after editing.
- The tables of the downloads are defined once, in `downloads.py` (`TRAIT_COLUMNS` and the other lists). The TSV files, the README, `csv-metadata.json` and the Downloads page are all written from them.
- Settings that differ between deployments come from the environment. Do not add paths or host names to the code.

## How to extend

**Show a new property on the taxon page.**
Add it to the records in your RDF, query it in `taxonRecords` in `app.js`, and show it where the record is drawn.
If it should appear in the downloads, add a column to `TRAIT_COLUMNS` in `downloads.py`.
The test `test_downloads_have_every_graph_and_flat_tables` shows how the tables are tested.

**Add a kind of record.**
Choose a type in the `fb:` namespace and a graph file name. Add the file name to `SHARED_FILES` or the per-source kinds in `build.py`, count it in `Scan.quad` if the Overview should show it, and add a query to `app.js`.
Add a record of the new kind to `examples/make_example.py` and run it again; `tests/test_parts.py` fails until the committed example files match.

**Add a check.**
Add the code to `preflight`, `smoke` or `parity` in `checks.py` with a new id, add a line to the table in [reference.md](reference.md#checks), and test it in `tests/test_site_pipeline.py` (for `preflight` and `smoke`, with the example release).

**Add a command.**
Write `main(argv)` in a module and add it to `COMMANDS` in `cli.py` and to the list in `docs/usage.md`.

**Add a country, province or alias to the Map.**
Edit `country_names.json` (names to ISO alpha-3), `ALIASES` or `SUBDIVISIONS` in `places.py`.

**Another triple store.**
The release is N-Quads files. QLever is one way to serve them. Any store that loads N-Quads and answers SPARQL 1.1 over the union of the named graphs works with the site, if it passes `flopo-atlas check smoke`.
Note that QLever does not accept `(SAMPLE(?x) AS ?x)` (an aggregate named after a variable of its own body); do not write such queries in `app.js`.

## Left out of this repository, on purpose

The source repository also had these. They are not here.

- The conversion of annotations to RDF and the passes that clean them (position, plant group, bryophyte terms, duplicate descriptions). They belong to `flopo-model` and `flopo-extract`.
- The matching of taxon names to checklists, including its language-model step.
- The rebuild script that re-annotates every flora after an ontology release.
- The builder of the iNaturalist catalogue (it calls a web service).
- The older static browser with a precomputed JSON file (superseded by this site), and a compose plan for a PostgreSQL database and an API whose files are not in the source.
- The blue-green deployment script with its checks and cron monitor.
