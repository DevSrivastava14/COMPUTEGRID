"""Smoke tests for the static ComputeGrid web UI served at /."""

from fastapi.testclient import TestClient


def test_index_serves_monte_carlo_workload(client: TestClient):
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    html = res.text
    assert 'value="monte_carlo_attenuation"' in html
    assert "n_photons" in html
    assert "thickness" in html
    assert "analytic_transmission" in html
    assert 'id="mc-banner"' in html


def test_index_contains_thickness_scan_and_inline_svg(client: TestClient):
    res = client.get("/")
    assert res.status_code == 200
    html = res.text
    assert 'id="scan-form"' in html
    assert 'id="btn-scan"' in html
    assert 'id="scan-svg"' in html
    assert 'id="scan-table-wrap"' in html
    assert "fetch('/campaigns'" in html
    # Zero external JS dependencies / build steps
    assert "<script src=" not in html
