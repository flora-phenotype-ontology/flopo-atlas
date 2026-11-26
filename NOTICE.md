# Third-party material

This repository copies or loads the following. Each keeps its own licence.

| Material | Where | Licence |
|---|---|---|
| Excerpt of the Plant Ontology (a few terms and their ancestors, without definitions) | `examples/ontology/po-excerpt.obo` | CC BY 4.0, <https://creativecommons.org/licenses/by/4.0/>. The Plant Ontology is at <https://obofoundry.org/ontology/po.html>. |
| Excerpt of PATO (a few terms and their ancestors, without definitions) | `examples/ontology/pato-excerpt.obo` | CC BY 3.0, <https://creativecommons.org/licenses/by/3.0/>. PATO is at <https://obofoundry.org/ontology/pato.html>. |
| Country outlines and the country names of the Map page | `src/flopo_atlas/web/data/countries.geojson`, `src/flopo_atlas/country_names.json` | Natural Earth, public domain, <https://www.naturalearthdata.com/about/terms-of-use/>. |
| FLOPO class identifiers and labels in `examples/ontology/flopo-terms.tsv` | the example terms table | CC0, as the Flora Phenotype Ontology (<https://github.com/flora-phenotype-ontology/flopoontology>). |

Not included, but loaded by the browser from the public internet when a page opens: Leaflet
(<https://leafletjs.com/>, BSD 2-Clause) and web fonts from Google Fonts. Both are named in
`src/flopo_atlas/web/index.html`. A deployment that must work without them has to host copies.

Python packages that the code imports: `pyoxigraph` (MIT or Apache-2.0) and `rdflib` (BSD 3-Clause).
`playwright` (Apache-2.0) is needed only for `flopo-atlas check crawl`.
