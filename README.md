# flopo-atlas

`flopo-atlas` is the web site that lets people browse and search plant traits annotated with FLOPO, per taxon and per trait, with downloads and a SPARQL endpoint.
It takes checked annotation RDF as input and builds from it the data, the web files and the downloads that the site serves.
It also holds the browser code, a small local server, the vote service for readers, and a generic recipe to deploy the site.

The example data in `examples/` are invented. They are not flora text and the taxa are not real.

## How it relates to the other FLOPO repositories

| Repository | What it is |
|---|---|
| [`flopoontology`](https://github.com/flora-phenotype-ontology/flopoontology) | The ontology and its release process. |
| `flopo-extract` | Reads flora descriptions and writes trait statements as annotations (language-model extraction). |
| `flopo-model` | The annotation data model, normalisation, annotation patterns, every check, and conversion to RDF and OWL (Python package `flopo_model`). |
| `flopo-atlas` (this one) | The web site that serves the annotated traits. |
| `FLOPOVision` | Trait recognition from photographs. |

`flopo-atlas` does not contain conversion or checking code of `flopo-model`.
Its input is RDF that has already been converted and checked.
When `flopo-model` is ready, it is the source of that RDF.
Until then, the format of the input is described in [docs/reference.md](docs/reference.md).

## Install

You need Python 3.10 or newer, and on the machine that makes downloads a Unix shell with `grep`, `sed` and `gzip` (`pigz` is used if present).

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
```

This installs the command `flopo-atlas`.
`pip install -e ".[crawl]"` adds Playwright, which only the browser check needs.

## Quick start 1: run the atlas on the example data

```bash
flopo-atlas build --input examples/rdf --out build/data \
  --po examples/ontology/po-excerpt.obo --pato examples/ontology/pato-excerpt.obo \
  --flopo-terms examples/ontology/flopo-terms.tsv --patterns examples/patterns.json
flopo-atlas release --data build/data --out build/releases --stamp 20260101-1200
flopo-atlas downloads build/releases/20260101-1200
flopo-atlas metadata build/releases/20260101-1200
flopo-atlas serve --release build/releases/20260101-1200
```

Then open <http://127.0.0.1:8777/>. Stop the server with Ctrl-C.

`build` reads the RDF and the two ontology excerpts and writes `build/data`.
`release` makes a release directory from it: N-Quads files, the web files, the taxon index and the country counts.
`downloads` and `metadata` add the bulk downloads and the description of the dataset.
`serve` loads the release into a small in-memory store and serves the site and a SPARQL endpoint on one port.
The Map page loads the Leaflet library from the internet, so it needs a network connection.

## Quick start 2: build from your own annotation RDF

Put your RDF files into one directory, with the file names that [docs/reference.md](docs/reference.md) describes (`<source>-index.ttl`, `taxa.ttl`, and so on).
You also need the Plant Ontology and PATO as OBO files, and, if your data use FLOPO classes, a table of them:

```bash
flopo-atlas terms flopo.owl -o build/flopo-terms.tsv      # from a FLOPO release in OWL
flopo-atlas build --input my-rdf --out build/data --po po.obo --pato pato.obo --flopo-terms build/flopo-terms.tsv
flopo-atlas release --data build/data --out build/releases
```

Then continue as in quick start 1.
[docs/usage.md](docs/usage.md) shows every command with an example.

## Quick start 3: deploy

[docs/deployment.md](docs/deployment.md) describes a generic recipe: QLever for the endpoint, nginx in front, the vote service, all in containers, configured through the environment (`.env.example`).
The recipe contains no host names, accounts or secrets.
Its container files were checked for syntax only. They were not run with a real QLever image (see the page).

## Tests

```bash
pytest
```

The tests run offline and need no key.
They build the example data, make a release, start the local server on a free port, run the checks against it, and stop it.
See [docs/development.md](docs/development.md).

## What is not covered

- Conversion of annotations to RDF and the checks of the annotations: `flopo-model`.
- Reading flora text and extracting statements: `flopo-extract`.
- Matching taxon names to a checklist. The `taxa` file of the input already carries the taxa.
- The catalogue of iNaturalist photographs on the taxon pages. The site reads an optional `inaturalist.json`; this repository has no code that makes it.
- Switching between releases without downtime, and monitoring. The old deployment had scripts for this; they are not part of the generic recipe.
- A test of the container recipe against real images.

## Documentation

| Page | Contents |
|---|---|
| [docs/concepts.md](docs/concepts.md) | What the atlas does, the data flow, the graphs, the vocabulary. |
| [docs/usage.md](docs/usage.md) | Every command, with a worked example. |
| [docs/reference.md](docs/reference.md) | Input formats, output files, configuration, checks. |
| [docs/development.md](docs/development.md) | Tests, layout, how to extend. |
| [docs/deployment.md](docs/deployment.md) | The deployment recipe. |
| [docs/photo-traits.md](docs/photo-traits.md) | The Photo traits page: maps of traits read from iNaturalist photographs, and its files. |

## Licence

The code is under the BSD 3-Clause licence ([LICENSE](LICENSE)).
The example data are CC0 ([LICENSE-data.txt](LICENSE-data.txt)).
Third-party material is listed in [NOTICE.md](NOTICE.md).
