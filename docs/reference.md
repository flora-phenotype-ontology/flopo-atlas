# Reference

Formats, configuration and checks.
For the commands see [usage.md](usage.md); for the idea behind them see [concepts.md](concepts.md).

## Input format

The input of `flopo-atlas build` is a directory of RDF files in Turtle (`.ttl`) or N-Triples (`.nt`), encoded as UTF-8.
Other file names are an error.
In the examples, `fb:` is `http://phenomebrowser.net/flopo/browse#`, `obo:` is `http://purl.obolibrary.org/obo/`, and `BASE` is `http://phenomebrowser.net/flopo/`.

| File | Graph | Required |
|---|---|---|
| `<source>-index` | `<source>/index` | at least one. `<source>` is a key of lowercase letters, digits and hyphens. |
| `<source>-places` | `<source>/places` | no |
| `<source>-assertions` | `<source>/assertions` | no |
| `taxa` | `taxa` | yes |
| `annotation-classes` | `annotation-classes` | no |
| `merged` | `merged` | no |
| `conflicts` | `conflicts` | no |
| `sources.tsv` | none | no |

`examples/rdf/` has one of each except `-assertions`.
`examples/make_example.py` writes them and shows how the pieces fit.

### Trait records (`<source>-index`)

A record is a subject of type `fb:TraitRecord`, with IRI `BASE flora-assertion/<id>`.

| Property | Value | Notes |
|---|---|---|
| `fb:taxon` | taxon IRI | Required. The taxon must be in the `taxa` file. The taxon also points back with `fb:record`, so a `DESCRIBE` of the taxon leads to its records. |
| `fb:source` | `BASE saudi-flora/source/<key>` | Required. `<key>` must be the key of the file. |
| `fb:bearer` | `obo:` IRI | Required. The plant part: a Plant Ontology class, or a FLOPO class. |
| `fb:quality` | `obo:` IRI | Required. The value: a PATO or FLOPO class. For a measurement, the attribute itself (length). A record with alternatives ("white or pink") has several. |
| `fb:status` | string | Required. The result of the checks upstream. `accepted`, `review` and `blocked` are counted separately on the Coverage page. |
| `fb:text` | string | Required. The words of the source for this statement. |
| `fb:negated` | boolean | Required. True for "not spiny", "stipules absent". |
| `rdfs:label` | string | The annotation in words. The build writes one from the term labels if it is missing. |
| `fb:organGroup`, `fb:traitGroup` | `fb:organ-<key>`, `fb:trait-<key>` | The build adds them if they are missing. |
| `fb:context` | string | The sentence or clause around the statement. |
| `fb:evidence` | `obo:ECO_0007319` | The kind of evidence. |
| `fb:attribute` | `obo:` IRI | The PATO attribute of the value (colour, shape). |
| `fb:low`, `fb:high` | decimal | A measurement. With `fb:unit` (an `obo:UO_…` IRI) and `fb:unitSymbol` (string). |
| `fb:phenotypeClass` | annotation class IRI | The OWL class of the record, in `annotation-classes`. |
| `fb:flopoClass` | `obo:FLOPO_…` | The FLOPO class the record falls under. |

The pages also read these optional properties, which describe how a statement was said:
`fb:qualifier`, `fb:frequency`, `fb:valueOperator`, `fb:alternative` (a node with `fb:quality`, `fb:frequency`, `fb:text`), `fb:fromValue`, `fb:toValue`, `fb:relation`, `fb:fromText`, `fb:toText`, `fb:container`, `fb:collectionSize`, `fb:stage`, `fb:bearerState`, `fb:positionedPart`, `fb:statedBearer`, `fb:scope`, `fb:partQuality`, `fb:towards`, `fb:whole`, `fb:wholeQuality`, `fb:specimenCondition`, `fb:countWord`, `fb:countPosition`, `fb:ratioNumerator`, `fb:ratioDenominator`, `fb:minExtreme`, `fb:maxExtreme`, `fb:lowExclusive`, `fb:highExclusive`.
The Patterns page and the downloads list the same properties.
The code does not check their values.

A statement that could not be annotated is a node of type `fb:PendingStatement` with `fb:taxon`, `fb:source`, `fb:text` (the words), `fb:reason` (a short code, shown as text), and optionally `fb:context`, `fb:entityText`, `fb:qualityText`.

A source may also put growth traits in the index graph (see below).

### Places (`<source>-places`)

- `fb:Occurrence`: `fb:taxon`, `fb:source`, and any of `fb:locality` (text), `fb:region` (an IRI that can carry an `rdfs:label`), `fb:lat`, `fb:lon` (decimal), `geo:asWKT`, `fb:featureType`, `fb:basis`, `fb:verbatimLocality`.
- `fb:GrowthTrait`: `fb:taxon`, `fb:source`, `fb:trait` (a key such as `flowering`), `rdfs:label`, `fb:value` (text), optionally `fb:low`, `fb:high`, `fb:unit`, `fb:month` (1 to 12, repeated).

The Map page counts a place record for a country when its `fb:locality` names a country, a province of one of the countries in `places.py`, or a list of such names.
Other localities are listed as not placed.

### Taxa (`taxa`)

- `fb:Taxon`: `rdfs:label` (the name without author), and optionally `fb:authorship`, `fb:family`, `fb:order`, `fb:wfo`, `fb:ipni`, `fb:vernacularName`, `fb:nativeRange`, `fb:elevationMin`, `fb:elevationMax`, and notes `fb:abundance` and `fb:habitat` (nodes with `rdfs:label` and `fb:source`).
  The IRI is `BASE taxon/<key>`; the key may contain letters, digits, `.`, `_`, `~` and `-`.
- Names the sources print: `<taxon> fb:printedName <BASE taxon-name/<key>/<source key>/<hex digits>>`, and on that node `fb:name`, `fb:source`, and optionally `fb:page`, `fb:nameStatus`, `fb:standardName`, `fb:ipni`.

The taxa file is how taxon names reach the site.
This repository does not match names to a checklist.

### Annotation classes, merged ranges, conflicts

- `annotation-classes`: OWL classes `BASE annotation-class/<id>` with `owl:equivalentClass` and a class expression. The site shows them by `DESCRIBE`.
- `merged`: `fb:MergedTrait` nodes with `fb:taxon`, `rdfs:label`, `fb:bearer`, `fb:attribute`, `fb:phenotypeClass`, `fb:unit`, `fb:unitSymbol`, `fb:low`, `fb:high`, `fb:sourceCount` and `fb:member` (the records merged).
- `conflicts`: `fb:Conflict` nodes with `fb:taxon`, `fb:kind`, `rdfs:comment`, `fb:member` (two or more records) and `fb:betweenSources` (boolean).

### The sources table (`sources.tsv`)

Tab-separated, with a header. Columns:

| Column | Meaning |
|---|---|
| `key` | The source key; it must have an `-index` file. |
| `title` | Full title, shown on the Overview and Coverage pages. |
| `short` | Short name. Default: the title. |
| `area` | Countries the source covers, as ISO 3166-1 alpha-3 codes separated by commas. A taxon that the source describes is counted for them on the Map. Empty for a worldwide source. |
| `phenotype_rows` | The number of trait statements the source gave. Default: records plus pending statements. |
| `rows_formalized` | How many of them became records. Default: the number of records. |

The two counts feed the percentage on the Overview and Coverage pages.
Give them if you know them.
The defaults make a source look complete.

### Optional files given with options

- FLOPO terms table (`--flopo-terms`), tab-separated: `iri` (CURIE like `FLOPO:0987002`), `label`, `synonyms` (joined with `|`), `parent` (the nearest PO or PATO class, as a CURIE). `flopo-atlas terms` writes it.
- `patterns.json` (`--patterns`): `{"model": html, "intro": html, "patterns": [{"id", "title", "intent", "wording", "selector", "html", "source"}]}`. `selector` is a SPARQL fragment over `?r` (a record) that only records of the pattern match; the page runs it to show examples. Without the file, the Patterns page says so.
- `inaturalist.json`: `{"taxa": {<taxon key>: {...}}}`, put into the data directory by hand. The release step copies it. Without it the release writes `{"taxa":{}}`. This repository has no code that writes this file.
- `about.html`: a fragment that the About page adds to its text. Put it beside `index.html` in the web directory of a release. It is not made by any step.

## Output

### Data directory

```
data/
  rdf/<graph file>.nt    one N-Triples file per graph (and flopo.owl or flopo.ttl, if given)
  manifest.json          graph name -> graph IRI and file (relative to the data directory)
  summary.json           counts per source and for the taxa
  attributes.json        {"of": {value: attribute}, "label": {attribute: name}}
  sources.tsv            a copy of the sources table, for the Map
  patterns.json          if given
```

`summary.json` holds, per source: `assertions` (records), `gate_<status>`, `pending`, `occurrences`, `growth_traits`, `phenotype_rows`, `rows_formalized`; and `merged_ranges`, `conflicts` (counts per kind), `unlabelled_terms`, and `taxa` (`taxa`, `with_wfo`, `with_ipni`, `families`, `per_source`, `in_all_sources`).
An optional entry `starters` names the taxa of the first two cards on the overview page: `{"taxon": {"key": "<taxon key>", "label": "<name>", "floras": 3}, "compare": [{"key": "...", "label": "..."}, {"key": "...", "label": "..."}]}`. Without it the cards lead to the Taxa and Compare pages.

### Release directory

```
<stamp>/
  rdf/NN-<graph>.nq      N-Quads, blank nodes prefixed per file
  web/                   index.html, app.js, styles.css, data/countries.geojson, summary.json, places.json,
                         taxa.json, country-taxa.json, attributes.json, patterns.json, inaturalist.json,
                         precomputed-queries.json, release.json, downloads.json, void.ttl, dataset.jsonld,
                         versions.json, (precomputed/)
  downloads/             rdf/*.nq.gz, rdf/plain-records.nt.gz, tsv/*.tsv.gz, tsv/csv-metadata.json, README.txt,
                         SHA256SUMS.txt, downloads.json, void.ttl, dataset.jsonld, CITATION.cff, LICENSE.txt
  release.json           stamp, creation time, commit of this package if it is a git checkout, triples per graph, SHA-256
  checks.json            results of `flopo-atlas check`
```

`web/taxa.json` is `{"sources": [...], "families": [...], "taxa": [[key, label, authorship, family index, records, [source indexes], vernacular names], ...]}`.
`web/places.json` has, per country (ISO alpha-3), the number of taxa, place records, sources and the first localities, and a list of localities not placed.

The columns of every TSV table are listed in `downloads/README.txt` and in `downloads/tsv/csv-metadata.json`.
Both are written from one list in `src/flopo_atlas/downloads.py`.

### The local server

| Request | Answer |
|---|---|
| `GET` or `POST /sparql` | SPARQL 1.1 query; JSON, CSV, TSV or XML by `Accept` or `?format=`; Turtle or N-Triples for `CONSTRUCT` and `DESCRIBE`. A syntax error is 400. Updates are not accepted. |
| `GET /<namespace>/<id>` for an IRI in the data | Turtle (`DESCRIBE`) if the `Accept` header asks for RDF, else a 303 redirect to the browser. |
| `GET /dataset`, `/release/<version>` | `void.ttl` for RDF, else a redirect to the Downloads page. |
| `GET /downloads/...` | The files of the release (only with `--release`). |
| other paths | The files of the browser; the page for unknown paths. |

### The vote service

| Request | Answer |
|---|---|
| `GET /feedback/health` | Whether the service is up. |
| `GET /feedback/state?taxon=<IRI>` | Vote counts for the records of a taxon, and the voter's own votes. |
| `POST /feedback/vote` | A vote `{"record": IRI, "vote": "up" or "down" or "none", "reason", "comment"}`. The service asks the endpoint (header `X-Atlas-Sparql`) whether the record exists. |
| `GET /feedback/login/<provider>`, `GET /feedback/callback/<provider>`, `POST /feedback/logout` | Sign-in with GitHub or ORCID, if configured. |

Anonymous votes are kept apart from named votes.
The address of an anonymous voter is not stored; a keyed hash of it is.
A vote never changes the atlas data.

## Configuration

All settings are environment variables. `.env.example` lists them with comments.

| Variable | Read by | Meaning | Default |
|---|---|---|---|
| `ATLAS_PUBLIC_URL` | `metadata`, `downloads`, `check` | Public address of the site. The description of the dataset and the downloads README use it. | the identifier space |
| `ATLAS_TITLE`, `ATLAS_DESCRIPTION`, `ATLAS_RIGHTS` | `metadata` | Title, description and rights statement of the dataset. | `FLOPO Trait Atlas` and a short text |
| `ATLAS_CREATOR`, `ATLAS_CREATOR_ID`, `ATLAS_PUBLISHER` | `metadata` | Creator name, an IRI for it (optional), publisher. | `The FLOPO developers` |
| `ATLAS_REPOSITORY` | `metadata` | Repository URL, used in the citation and as contact. | this repository |
| `ATLAS_LICENSE`, `ATLAS_LICENSE_NAME`, `ATLAS_LICENSE_SPDX` | `metadata`, `downloads`, `check` | The licence of the data in the description, in `LICENSE.txt` and in `CITATION.cff`. | CC0 1.0 |
| `ATLAS_HISTORY` | `metadata` | Path of the table of data versions. | `data-releases.tsv` |
| `ATLAS_CHROMIUM` | `check crawl` | A browser binary. | the one Playwright installed |
| `ATLAS_PARITY_MAX_TRIPLES`, `ATLAS_PARITY_SAMPLE_TRIPLES` | `check parity` | Size above which the comparison runs on a sample; size of the sample. | 30 000 000; 12 000 000 |
| `FEEDBACK_SECRET` | `feedback serve` | Signs sessions and keys the address hash. At least 32 characters. | none; required |
| `FEEDBACK_PUBLIC_BASE` | `feedback serve` | Public address, for sign-in redirects. | the request's host |
| `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `ORCID_CLIENT_ID`, `ORCID_CLIENT_SECRET` | `feedback serve` | Sign-in with GitHub or ORCID, when both values of a provider are set. | none |

The deployment files read more variables (`ATLAS_RELEASES_DIR`, `ATLAS_RELEASE`, images, memory); see [deployment.md](deployment.md).

Two things are fixed in the code and not configurable:

- the identifier space `http://phenomebrowser.net/flopo/` of the data IRIs and the `fb:` namespace;
- the graph names `<identifier space>saudi-flora/graph/<name>` and source IRIs `<identifier space>saudi-flora/source/<key>`.
  The path segment `saudi-flora` is historical: the atlas began with two floras of Saudi Arabia, and published IRIs do not change. `flopo-model` writes the same IRIs.

## Checks

`flopo-atlas check` prints one line per check: `PASS`, `WARN` or `FAIL`.
Warnings do not stop anything.
The ids follow the checks of the deployment that this repository comes from.
Some numbers are missing because the check was left out.

| Id | Command | What it verifies |
|---|---|---|
| C2 | preflight | No local paths, secrets or tokens in literals of the data graphs. |
| C3a | preflight | Every N-Quads file matches its SHA-256 in `release.json`. |
| C3b | preflight | Every graph parses with its recorded triple count. |
| C4a | preflight | IRIs in the data namespace are under the identifier space. |
| C4b | preflight | No `w3id`, `file:` or localhost IRIs. |
| C4c, C4d | preflight | Only with a `flopo` graph: every FLOPO class used is declared in it (fail); none is deprecated (warning). |
| C5a to C5c | preflight | Only with `--value-terms`: provisional value terms carry the mark `IAO:0000125`; every term of the block `FLOPO_0991…` used is in the table. |
| C6 | preflight | Only with `--previous`: accepted records per source and taxa are not more than 1% below the previous release. |
| C18 | crawl | Every page opens in a headless browser without console errors, failed requests or error messages. |
| C7 | parity | QLever's triple count per graph equals `release.json`. |
| C8 | parity | OWL class expressions are complete: counts of `intersectionOf`, `unionOf`, `complementOf`, restrictions and list cells equal Oxigraph's. |
| C9a to C9c | parity | Every browser query runs on QLever, gives the same number of rows as Oxigraph, and the same values (a small share of differing cells is allowed). |
| C10 | parity | Every browser query answers within 2 s (warning) or 5 s (failure). |
| C11 | parity | `DESCRIBE` returns the same triples as the local server. |
| C13a to C13f | smoke | Page, static files, download files with their sizes and checksum, the iNaturalist file, the attribute table, the dataset description. |
| C14 | smoke | The endpoint answers with the release's triple count. |
| C15a to C15d | smoke | `?format=csv`, Turtle for `CONSTRUCT`, CORS header, malformed query is 400. |
| C16a to C16c | smoke | A data IRI returns Turtle; the same IRI redirects a browser; a taxon IRI opens the taxon page. |
| C17 | smoke | The endpoint refuses updates. |
| C19a, C19b | smoke | The vote service answers; a malformed vote and a vote on an unknown record are refused. |

The tests run C2 to C4b, C13 to C17 against the example release and the local server.
C7 to C11 need QLever and C18 needs a browser; the tests do not run them.
C18 was run by hand against the local server on the example data (23 pages, no errors).
