#!/usr/bin/env bash
# Build the QLever index of a release: deploy/build-index.sh RELEASES_DIR/STAMP
#
# Reads rdf/*.nq of the release and writes index/ beside it, with the QLever image of
# QLEVER_IMAGE (default adfreiburg/qlever:latest; pin an image digest for a real deployment).
# The memory settings are small on purpose; raise QLEVER_INDEX_MEMORY and QLEVER_INDEX_THREADS for
# large data.
set -euo pipefail

release=$(cd "${1:?usage: build-index.sh RELEASE_DIR}" && pwd)
image=${QLEVER_IMAGE:-adfreiburg/qlever:latest}

[[ -d $release/rdf ]] || { echo "build-index: no rdf/ in $release" >&2; exit 1; }
mkdir -p "$release/index"
files=()
for f in "$release"/rdf/*.nq; do
  [[ -s $f ]] && files+=(-f "rdf/$(basename "$f")")
done
echo '{"num-triples-per-batch": 1000000}' > "$release/index/settings.json"
docker run --rm -u "$(id -u):$(id -g)" -v "$release:/data" -w /data --entrypoint /qlever/qlever-index "$image" \
  -i index/atlas "${files[@]}" -F nq -s index/settings.json \
  -j "${QLEVER_INDEX_THREADS:-2}" -m "${QLEVER_INDEX_MEMORY:-6G}" > "$release/index.log" 2>&1 \
  || { tail -20 "$release/index.log" >&2; echo "build-index: the index could not be built" >&2; exit 1; }
echo "index written to $release/index"
