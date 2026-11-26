"""The ``flopo-atlas`` command: one entry point for the steps of the atlas.

    flopo-atlas build      checked RDF  -> data directory
    flopo-atlas release    data directory -> release directory (rdf, web, downloads)
    flopo-atlas downloads  write the bulk downloads of a release
    flopo-atlas metadata   write the dataset description of a release
    flopo-atlas serve      serve a release or a data directory on a local port
    flopo-atlas check      checks of a release and of a running site
    flopo-atlas precompute store the answers of the site-wide queries in a release
    flopo-atlas terms      FLOPO release (OWL) -> terms table for the build
    flopo-atlas feedback   the service that receives votes on annotations
    flopo-atlas places     count taxa and place records per country
    flopo-atlas taxa-index write the static taxon index of a release
"""

from __future__ import annotations

import importlib
import sys

COMMANDS = {
    "build": "flopo_atlas.build",
    "release": "flopo_atlas.release",
    "downloads": "flopo_atlas.downloads",
    "metadata": "flopo_atlas.metadata",
    "serve": "flopo_atlas.server",
    "check": "flopo_atlas.checks",
    "precompute": "flopo_atlas.precompute",
    "terms": "flopo_atlas.terms",
    "feedback": "flopo_atlas.feedback",
    "places": "flopo_atlas.places",
    "taxa-index": "flopo_atlas.taxa_index",
    "attributes": "flopo_atlas.attributes",
}


def main(argv: list[str] | None = None) -> int:
    """Run a subcommand; returns the exit code."""

    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"-h", "--help"} or args[0] not in COMMANDS:
        print(__doc__)
        return 0 if args and args[0] in {"-h", "--help"} else (2 if args else 0)
    module = importlib.import_module(COMMANDS[args[0]])
    result = module.main(args[1:])
    return result if isinstance(result, int) else 0


if __name__ == "__main__":
    sys.exit(main())
