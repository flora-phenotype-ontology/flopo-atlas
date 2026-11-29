"""The photo-trait maps are linked into a release's web folder unchanged, and the page knows them."""
import gzip
import json
from pathlib import Path

from flopo_atlas.release import _photomap

WEB = Path(__file__).resolve().parents[1] / "src" / "flopo_atlas" / "web"


def test_photomap_files_are_linked_into_the_release(tmp_path):
    data, release = tmp_path / "data", tmp_path / "release"
    world = data / "photomap" / "flower_colour" / "world.json.gz"
    fine = data / "photomap" / "fine" / "flower_colour" / "g" / "Iris.json.gz"
    for path, doc in ((world, {"values": ["blue", "yellow"], "cell": 1.0, "cells": [[10.0, 20.0, 3, 67, 33]]}),
                      (fine, {"cell": 0.25, "cells": [], "species": {}})):
        path.parent.mkdir(parents=True)
        with gzip.open(path, "wt") as handle:
            json.dump(doc, handle)
    (data / "photomap" / "traits.json").write_text('{"traits": {}}')
    (release / "web").mkdir(parents=True)
    _photomap(release, data)
    copied = release / "web" / "photomap" / "flower_colour" / "world.json.gz"
    with gzip.open(copied, "rt") as handle:
        assert json.load(handle)["cells"] == [[10.0, 20.0, 3, 67, 33]]
    assert (release / "web" / "photomap" / "fine" / "flower_colour" / "g" / "Iris.json.gz").is_file()
    assert (release / "web" / "photomap" / "traits.json").is_file()


def test_photomap_is_optional(tmp_path):
    (tmp_path / "release" / "web").mkdir(parents=True)
    _photomap(tmp_path / "release", tmp_path / "data")
    assert not (tmp_path / "release" / "web" / "photomap").exists()


def test_page_has_the_photo_traits_view():
    assert 'href="#/photos"' in (WEB / "index.html").read_text()
    app = (WEB / "app.js").read_text()
    assert "async function photoTraits(" in app and 'section === "photos"' in app
