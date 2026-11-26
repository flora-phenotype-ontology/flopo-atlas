# Deployment

This is a generic recipe.
It uses containers: QLever answers SPARQL, the vote service keeps votes, and nginx serves the files of one release and passes queries and votes on.
Nothing in it names a host, an account or a secret. Settings come from the environment (`.env.example`).

**What was tested.** The nginx template has valid syntax (`nginx -t`, a test runs it when nginx is installed). `docker compose config` accepts the compose file. The site files and the checks were run against the local server on the example data.
**What was not tested.** The containers were not started: no QLever image was pulled, and the index build and the compose stack were not run. The commands follow those of the deployment this repository comes from, which ran QLever, nginx and the vote service this way. Expect to adjust them.

## What you need

- Docker with Compose v2.
- The package installed (`pip install -e .`) on the machine that builds releases.
- A release made by `flopo-atlas release` with downloads and metadata ([usage.md](usage.md)).
- Disk for the release and its index. The release holds the N-Quads files and the gzipped downloads; the index comes on top of them.
- A reverse proxy with TLS in front, if the site is public. `deploy/reverse-proxy.example.conf` is a starting point.

## Steps

1. **Settings.** Copy `.env.example` to `.env` and fill it in. At least: `ATLAS_RELEASES_DIR`, `ATLAS_RELEASE`, `ATLAS_FEEDBACK_DIR`, `ATLAS_UID`, `ATLAS_GID`, `FEEDBACK_SECRET`, `ATLAS_PUBLIC_URL`. Do not commit `.env`; it is git-ignored.

2. **Build and release** with the same environment, so that the description of the dataset names your address, licence and creator:

   ```bash
   set -a; . ./.env; set +a
   flopo-atlas build --input my-rdf --out build/data --po po.obo --pato pato.obo --flopo-terms terms.tsv
   flopo-atlas release --data build/data --out "$ATLAS_RELEASES_DIR" --stamp "$ATLAS_RELEASE"
   flopo-atlas downloads "$ATLAS_RELEASES_DIR/$ATLAS_RELEASE"
   flopo-atlas metadata "$ATLAS_RELEASES_DIR/$ATLAS_RELEASE"
   ```

3. **Index.** QLever reads N-Quads and writes an index into the release:

   ```bash
   deploy/build-index.sh "$ATLAS_RELEASES_DIR/$ATLAS_RELEASE"
   ```

   The script runs `qlever-index` in a container with small memory settings (`QLEVER_INDEX_MEMORY`, `QLEVER_INDEX_THREADS`). Raise them for large data. For a real deployment, pin the image by digest in `QLEVER_IMAGE`.

4. **Start.**

   ```bash
   docker compose --env-file .env -f deploy/docker-compose.yml up -d
   ```

   Only nginx publishes a port: `ATLAS_BIND:ATLAS_PORT` (default `127.0.0.1:8080`). QLever and the vote service are reachable only inside the compose network.

5. **Precompute and check.**

   ```bash
   flopo-atlas precompute http://127.0.0.1:8080/sparql "$ATLAS_RELEASES_DIR/$ATLAS_RELEASE/web"
   flopo-atlas check preflight "$ATLAS_RELEASES_DIR/$ATLAS_RELEASE"
   flopo-atlas check smoke http://127.0.0.1:8080/ --release "$ATLAS_RELEASES_DIR/$ATLAS_RELEASE"
   ```

   `smoke` also tests the vote service (checks C19a and C19b). For a larger test run `flopo-atlas check crawl` (needs Playwright), then `flopo-atlas check parity` with the queries it wrote and the address of QLever. QLever is not published by the compose file; run the parity check from a container on its network, or publish its port for the check and unpublish it afterwards.

6. **Put the proxy in front.** Use `deploy/reverse-proxy.example.conf`. Set `ATLAS_TRUSTED_PROXY` to the address the nginx container sees for the proxy.

## What the pieces do

| Piece | File | Notes |
|---|---|---|
| QLever | `docker-compose.yml`, `build-index.sh` | Read-only SPARQL endpoint over the release's index. Query timeout `QLEVER_TIMEOUT`, memory `QLEVER_MEMORY`. |
| nginx | `nginx/atlas.conf.template` | Serves `web/` and `downloads/` of the release in `ATLAS_RELEASE`; `/sparql` with CORS, `?format=` and a rate limit per client (`ATLAS_SPARQL_RATE`); data IRIs (`/taxon/<key>`, `/annotation-class/<id>`) as RDF or as a redirect to the page; `/dataset` and `/release/<version>`; `/feedback/` to the vote service. |
| Vote service | `feedback/Dockerfile` | Standard library only. Votes are in `ATLAS_FEEDBACK_DIR`, outside the releases, so they survive a change of release. Back this directory up yourself. |

The template fills in its `${ATLAS_*}` variables through the `envsubst` step of the nginx image.
It takes the address of the client from `X-Forwarded-For` only when the request comes from `ATLAS_TRUSTED_PROXY`.
The vote service gets that address in `X-Atlas-Client`.

## Changing and undoing a release

Make the new release and its index (steps 2 and 3), set `ATLAS_RELEASE` in `.env` to its stamp, and run `docker compose --env-file .env -f deploy/docker-compose.yml up -d` again. Compose restarts QLever and nginx on the new release. There is a short gap while they restart.
To go back, set the old stamp and run the same command. Keep the old release directory for that.

## Data IRIs

The data IRIs start with `http://phenomebrowser.net/flopo/`, the identifier space of the data.
The nginx recipe answers `/taxon/<key>` and the like at the address where it runs.
A data IRI resolves for the public only if the site is served at the address that the identifier space names. Otherwise the identifiers still work inside the site and in SPARQL, and they do not dereference.
Changing the identifier space is not supported: it is fixed in the code.

## Left out

- Zero-downtime switching with two QLever containers and automatic rollback after failed checks.
- A monitor that runs the checks on a timer.
- Copies of Leaflet and fonts: the browser loads them from the internet.
- Backups of the vote database.
