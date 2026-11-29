# Photo traits: maps of traits read from photographs

The **Photo traits** page (`#/photos`) shows, on a world map, the plant traits that the
[FLOPOVision](https://github.com/flora-phenotype-ontology/FLOPOVision) model reads from research-grade
iNaturalist photographs. There is one map per trait (26 traits: flower colour, growth form, leaf shape,
leaf hairs, fruit type and so on), for all plants or for one family, genus or species.

## What the page shows

- **Most frequent value per cell.** Each grid cell is coloured by the value most photographs in it show;
  a paler cell is mixed. Hovering shows the number of photographs and the share of every value.
- **Where chosen values occur.** Choose one or several values (for example blue, or blue together with
  purple) and the map draws a smoothed surface: either their share of the photographs in each place,
  or the number of photographs that show them. Smoothing is a Gaussian of about 1, 2 or 5 degrees, or
  none. The share scale runs to the 98th percentile of the shares, so that a rare value still shows
  where it is concentrated; places with few photographs are drawn pale.
- **Zoom.** Scroll or pinch. Cells are 1°; once zoomed in, the page loads a layer of 0.25° cells.
- **Accuracy.** Under the trait menu, the page states how often the model's most frequent value for a
  species agrees with the floras, on species of genera the model never saw in training, next to how
  often always answering the commonest value would agree. Traits other than flower colour are marked
  experimental: so far only flower colour has passed a check that regional patterns within a species
  are biological and not due to how plants were photographed.

The view is kept in the address, for example
`#/photos?trait=flower_colour&rank=genus&taxon=Iris&view=share&values=blue,purple&smooth=2`.

## Files

The page reads `photomap/` next to `index.html`. `flopo-atlas build` and `build-web` hard-link the
directory `photomap/` of the data directory into each release (it is optional; without it the page says
the maps are not available).

| File | Content |
|---|---|
| `traits.json` | per trait: label, which photographs count (`flowers`, `fruits`, `all`), held-out agreement with the floras, the commonest value and its agreement, the number of photographs (`photographs`) and the 15 most photographed species (`top`) |
| `TRAIT/index.json` | values, cell size, number of photographs, and `[name, rank, family, photographs, cells]` for every taxon; fetched only when the search box is used, since it is about 2 MB per trait |
| `TRAIT/world.json` | all photographs, per cell |
| `TRAIT/f/FAMILY.json` | one family, per cell, and its genera |
| `TRAIT/g/GENUS.json` | one genus, per cell, and every species of it, per cell |
| `fine/TRAIT/...` | the same files (without `index.json`) with 0.25° cells |

A cell is `[south, west, photographs, share of each value in per cent]`. Every file except `traits.json`
is stored gzip-compressed only (`world.json.gz`); nginx sends it as it is (`gzip_static always`, with
`gunzip on` for a client that does not accept gzip), see `deploy/nginx/atlas.conf.template`.

The maps are made by `flopo2/traitvision/bulk/` in the
[flopoontology](https://github.com/flora-phenotype-ontology/flopoontology) repository: BioCLIP 2
fingerprints of every research-grade vascular-plant photograph of iNaturalist, trait heads trained
without the photograph's genus, a flowering/fruiting score that chooses the photographs for flower and
fruit traits, and `bulk_map.py` for the grid cells.
