"""The deployment recipe: the nginx template has valid syntax and the compose file reads its settings from the environment."""

from __future__ import annotations

import re
import shutil
import socket
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
VARIABLES = {
    "ATLAS_RELEASE": "20260101-1200", "ATLAS_QLEVER_UPSTREAM": "127.0.0.1:7001", "ATLAS_FEEDBACK_UPSTREAM": "127.0.0.1:7010",
    "ATLAS_TRUSTED_PROXY": "127.0.0.1", "ATLAS_SPARQL_RATE": "10r/s",
}


def _fill(text: str) -> str:
    return re.sub(r"\$\{(ATLAS_[A-Z_]+)\}", lambda m: VARIABLES[m.group(1)], text)


def test_nginx_template_uses_only_variables_the_compose_file_sets():
    template = (ROOT / "deploy" / "nginx" / "atlas.conf.template").read_text()
    compose = (ROOT / "deploy" / "docker-compose.yml").read_text()
    used = set(re.findall(r"\$\{(ATLAS_[A-Z_]+)\}", template))
    assert used == set(VARIABLES)
    assert all(f"{name}:" in compose for name in used)


def test_every_setting_the_compose_file_reads_is_in_the_example_environment():
    compose = (ROOT / "deploy" / "docker-compose.yml").read_text()
    example = (ROOT / ".env.example").read_text()
    names = set(re.findall(r"\$\{([A-Z_]+)[:?-]", compose))
    missing = sorted(n for n in names if not re.search(rf"^{n}=", example, re.M))
    assert missing == []


def test_example_environment_holds_no_secret():
    values = dict(line.split("=", 1) for line in (ROOT / ".env.example").read_text().splitlines() if "=" in line and not line.startswith("#"))
    for name in ("FEEDBACK_SECRET", "GITHUB_CLIENT_SECRET", "ORCID_CLIENT_SECRET"):
        assert values[name] == ""


@pytest.mark.skipif(not shutil.which("nginx"), reason="nginx is not installed")
def test_nginx_accepts_the_template(tmp_path):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    conf = _fill((ROOT / "deploy" / "nginx" / "atlas.conf.template").read_text()).replace("listen 80;", f"listen 127.0.0.1:{port};")
    (tmp_path / "logs").mkdir()
    (tmp_path / "atlas.conf").write_text(conf)
    main = (f"pid {tmp_path}/nginx.pid;\nerror_log {tmp_path}/logs/error.log;\nevents {{}}\n"
            f"http {{ access_log off; client_body_temp_path {tmp_path}/b; proxy_temp_path {tmp_path}/p; fastcgi_temp_path {tmp_path}/f;\n"
            f"  uwsgi_temp_path {tmp_path}/u; scgi_temp_path {tmp_path}/s; include {tmp_path}/atlas.conf; }}\n")
    (tmp_path / "nginx.conf").write_text(main)
    done = subprocess.run(["nginx", "-t", "-p", str(tmp_path), "-c", str(tmp_path / "nginx.conf")], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
