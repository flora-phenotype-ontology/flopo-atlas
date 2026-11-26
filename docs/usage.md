# Usage

Every command is a subcommand of `flopo-atlas`.
`flopo-atlas` without arguments lists them; `flopo-atlas <command> --help` shows the options.
The examples run from the repository root on the example data.

## build

Checked RDF in, a data directory out.

```bash
flopo-atlas build --input examples/rdf --out build/data \
  --po examples/ontology/po-excerpt.obo --pato examples/ontology/pato-excerpt.obo \
  --flopo-terms examples/ontology/flopo-terms.tsv --patterns examples/patterns.json
```

| Option | Meaning |
|---|---|
| `--input DIR` | Directory with the RDF files. Names are fixed ([reference](reference.md#input-format)). |
| `--out DIR` | Data directory to write. It is created if it is missing. `DIR/rdf` is replaced. |
| `--po FILE`, `--pato FILE` | The Plant Ontology and PATO as OBO. They give labels, synonyms and groups. |
| `--flopo-terms FILE` | Table of FLOPO classes (from `flopo-atlas terms`). Without it, FLOPO terms have no label. |
| `--ontology FILE` | A FLOPO release (RDF/XML or Turtle). It becomes the graph `flopo`. Needed for check C4c. |
| `--patterns FILE` | `patterns.json` for the Patterns page. |
| `--sources FILE` | Sources table. Default: `sources.tsv` in the input directory. |
| `--allow-problems` | Build although the input checks found local paths, secrets or foreign IRIs. |

The command prints the summary (`summary.json`).
It warns when a term that the records use has no label in the given ontologies.
It stops with a message when a file name is not one of the fixed names, a file does not parse, `taxa` or the `-index` files are missing, or the input checks find a problem.

## release

```bash
flopo-atlas release --data build/data --out build/releases --stamp 20260101-1200
```

Writes `build/releases/20260101-1200/` with `rdf/`, `web/` and `release.json`.
The stamp starts with the build time (`YYYYMMDD-HHMM`); `downloads` and `metadata` take the data version from it.
The default stamp is the current time. The command refuses to overwrite an existing release.

`--base-release DIR` makes a release that changes only the web files: it links the RDF files and the downloads of the given release and replaces `web/`.

## downloads

```bash
flopo-atlas downloads build/releases/20260101-1200 [--jobs 8]
```

Writes `downloads/` in the release: gzipped N-Quads per graph, `rdf/plain-records.nt.gz`, TSV tables (`traits-<source>`, `traits-all`, `occurrences`, `growth-traits`, `taxa`, `taxon-names`, `terms`), `README.txt` with every column, `SHA256SUMS.txt` and `downloads.json`.
It also copies `downloads.json` to `web/` for the Downloads page.
The tables are read from the release's own N-Quads.
The command runs `bash`, `grep`, `sed`, `wc`, `head` and `tail` (Linux or macOS) and compresses with `pigz` if it is installed, else with `gzip`.

## metadata

```bash
flopo-atlas metadata build/releases/20260101-1200
```

Writes `void.ttl`, `dataset.jsonld`, `versions.json` (into `web/` and `downloads/`), `tsv/csv-metadata.json`, `CITATION.cff` and `LICENSE.txt`, and embeds the schema.org description in `web/index.html`.
Title, creator, licence and the public address come from the environment ([reference](reference.md#configuration)).
A table of versions with a note on what changed can be given in `data-releases.tsv` (columns `version`, `date`, `triples`, `changes`; path in `ATLAS_HISTORY`).
A version that is not in the table is added without a note.

## serve

```bash
flopo-atlas serve --release build/releases/20260101-1200 [--port 8777]
flopo-atlas serve --data build/data
```

Starts a local server on `127.0.0.1` (change with `--host`) and keeps running until you stop it.
With `--release` it serves the web files, the downloads and a SPARQL endpoint with the data IRIs of the release.
With `--data` it serves the browser files of the package and the files that are in the data directory.
Several pages need release files, so `--release` is the one to use.
`--store DIR` keeps the store on disk and reloads it only when the files change.
The server has no rate limit, no vote service, and is for local use.

## precompute

```bash
flopo-atlas precompute http://127.0.0.1:8777/sparql build/releases/20260101-1200/web
```

Runs the queries of `precomputed-queries.json` against the endpoint and writes `web/precomputed/<name>.json`.
The endpoint can be the local server or the deployed one.

## check

Checks of a release and of a running site. Every check prints one line and is appended to `checks.json` of the release; the command exits with 1 when a check fails. The check ids are in the [reference](reference.md#checks).

```bash
flopo-atlas check preflight build/releases/20260101-1200 [--previous OLD_RELEASE] [--value-terms TABLE]
flopo-atlas check smoke http://127.0.0.1:8777/ --release build/releases/20260101-1200 --no-review-service
flopo-atlas check crawl http://127.0.0.1:8777/ --out queries.jsonl --release build/releases/20260101-1200
flopo-atlas check parity RELEASE --qlever http://127.0.0.1:7001/ --queries queries.jsonl
flopo-atlas check parity-sample RELEASE --out SAMPLE_DIR
```

- `preflight` reads the files of the release only.
- `smoke` asks a running site: page, static files, downloads, dataset description, endpoint, data IRIs, refusal of updates, and the vote service unless `--no-review-service` is given. `--any-release` does not require the page to be the release.
- `crawl` opens every page in a headless browser and writes the queries it sees. It needs `pip install -e ".[crawl]"`, a Chromium for Playwright (`playwright install chromium`, or `ATLAS_CHROMIUM` for a browser you have), and the site must be reachable.
- `parity` compares the answers of a QLever endpoint with an in-memory Oxigraph store loaded from the same release.
- `parity-sample` writes a cut-down copy of a release that is too large for that comparison.

## terms

```bash
flopo-atlas terms flopo.owl -o build/flopo-terms.tsv
```

Writes the table of FLOPO classes (`iri`, `label`, `synonyms`, `parent`) from a FLOPO release in OWL.
`parent` is the nearest Plant Ontology or PATO class above the class.
Deprecated classes are left out.
This command needs the FLOPO release as a file. It is not part of the examples.

## feedback

```bash
FEEDBACK_SECRET=$(openssl rand -hex 32) flopo-atlas feedback serve --db feedback.sqlite --port 7010
flopo-atlas feedback export --db feedback.sqlite > votes.tsv
```

The vote service keeps readers' votes on records in an SQLite file. It never changes the atlas data. `serve` needs `FEEDBACK_SECRET` (32 characters or more). Sign-in with GitHub or ORCID is offered when the client id and secret of a provider are set ([reference](reference.md#configuration)).
`export` writes all votes as TSV.
In a deployment nginx forwards `/feedback/` to this service.

## places, taxa-index, attributes

These make files that `release` already makes. You need them only to run one step alone.

```bash
flopo-atlas places --rdf build/data/rdf -o places.json
flopo-atlas taxa-index build/data/rdf OUT_DIR
flopo-atlas attributes examples/ontology/pato-excerpt.obo attributes.json examples/ontology/flopo-terms.tsv
```

## Write the example data again

```bash
python examples/make_example.py
```

Rewrites the files in `examples/`. A test checks that the committed files are what the script writes.
