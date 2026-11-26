# Concepts and data flow

## What the atlas shows

A flora says things like "leaves ovate, 3-6 cm long, glabrous; petals white".
Each such statement is stored as one **trait record**: a taxon, a plant part (from the Plant Ontology), a quality (from PATO or FLOPO), and the sentence the statement was read from.
The atlas lets a reader:

- find a taxon and see all its records, grouped by plant part and kind of trait (the Taxa page);
- find a trait and see the taxa that have it (Traits, Identify);
- compare two taxa (Compare), see where taxa are recorded (Map), and see how much of each source is annotated (Coverage);
- see the sentence behind a record, and mark the record right or wrong (the vote service);
- download everything, as RDF and as tables (Downloads), and ask SPARQL questions (Query).

## Data flow

```
annotations --(flopo-model: convert, check)--> checked RDF files        not in this repository
                                                   |
                                    flopo-atlas build
                                                   v
                                             data directory   N-Triples per graph, manifest.json, summary.json
                                                   |
                                    flopo-atlas release
                                                   v
                                           release directory  rdf/*.nq   web/   release.json
                                                   |
                          flopo-atlas downloads, metadata, precompute
                                                   v
                                    + downloads/, void.ttl, versions.json, precomputed/
                                                   |
                       flopo-atlas serve (local)         or        QLever + nginx (deployment)
```

**Checked RDF** is the input of this repository.
`flopo-atlas` does not convert annotations and does not repeat the checks of the annotations.
It only checks what the site depends on: no local paths or secrets in the data, no foreign IRIs, and files that match their recorded checksums (see [reference.md](reference.md#checks)).

## The steps

1. **build** reads the RDF files (Turtle or N-Triples), checks them, writes them as N-Triples, and adds what the site needs and the input may lack: the plant-part group and the trait group of each record (found from the ancestors of the plant part in the Plant Ontology and of the quality in PATO) and a label. It writes the graph `vocab` with the label, synonyms and group of every term the records use, and the files `summary.json` and `attributes.json`.
2. **release** freezes the data directory into a release: every graph as an N-Quads file under its own graph name, the browser files, and the files computed from the RDF (`places.json`, `taxa.json`, `country-taxa.json`).
3. **downloads** writes the gzipped N-Quads, a plain N-Triples file without graphs, the tables as TSV, a README with every column, and checksums.
4. **metadata** writes the description of the dataset: `void.ttl` (VoID and DCAT), `dataset.jsonld` (schema.org), table descriptions (CSV on the Web), `CITATION.cff`, `LICENSE.txt` and `versions.json`.
5. **precompute** (optional) runs the site-wide counting queries once against a running endpoint and stores the answers as files, so that the overview opens fast. Without them the pages ask the endpoint.
6. **serve** loads a release into an in-memory store and serves the site and a SPARQL endpoint on one local port.
   A deployment uses QLever for the endpoint and nginx for the files instead ([deployment.md](deployment.md)).

## The graphs

Each input file is one named graph. Graph names are `<identifier space>saudi-flora/graph/<name>`.

| Graph | Holds |
|---|---|
| `<source>/index` | The trait records of one source (`fb:TraitRecord`), its statements not yet annotated (`fb:PendingStatement`), and growth traits. |
| `<source>/places` | Place records (`fb:Occurrence`) and growth traits of one source. |
| `<source>/assertions` | Optional: the OWL form of the records of one source. |
| `annotation-classes` | Optional: the OWL definition of each annotation class. |
| `merged` | Optional: numeric ranges merged over sources (`fb:MergedTrait`). |
| `conflicts` | Optional: pairs of records that cannot both hold of one plant (`fb:Conflict`). |
| `taxa` | The taxa (`fb:Taxon`) and the names the sources print for them. |
| `vocab` | Written by the build: labels, synonyms and groups of terms, the sources. |
| `flopo` | Optional: the FLOPO release, if `--ontology` is given. |

The SPARQL endpoint answers over the union of all graphs.

## Identifiers

- The data have their own identifier space, `http://phenomebrowser.net/flopo/`. Records are `…/flora-assertion/<id>`, taxa `…/taxon/<key>`, annotation classes `…/annotation-class/<id>`. Plant parts and qualities keep the OBO identifiers (`http://purl.obolibrary.org/obo/PO_0025034`).
- The record properties are in the namespace `fb:` = `http://phenomebrowser.net/flopo/browse#`. [reference.md](reference.md#input-format) lists them.
- The identifier space is fixed in the code. It is an identifier space, not an address. Where the site is served is set with `ATLAS_PUBLIC_URL`.
- The site resolves data IRIs relative to its own address: `/taxon/<key>` answers RDF to a program that asks for it and the taxon page to a browser. The IRIs resolve for real only if the site is served at the address the identifier space names.

## What the browser is

The browser is a static single-page site (`index.html`, `app.js`, `styles.css`).
It sends SPARQL queries to `sparql` next to it and reads a few JSON files that the release step writes.
It uses relative addresses, so the same files work at the root of a host and under a path.
It has no build step and no framework.
