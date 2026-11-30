"""Automated test suite for the Eigenvalue and Eigenvector Calculator."""

from __future__ import annotations

import numpy as np
import pytest

from app import app


@pytest.fixture()
def client():
    """Create a Flask test client."""
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def test_index_page_renders_required_sections(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Eigenvalue and" in html
    assert "Eigenvector Calculator" in html
    assert "How It Works" in html
    assert "Mathematical Formulas" in html
    assert "Project Team Members" in html
    assert "Calculate Eigenvalues and Eigenvectors" in html
    assert "Clear Matrix" in html
    assert "Example Matrix" in html


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "ok"
    assert "numpy_version" in data


def test_calculate_2x2_real_eigenvalues(client):
    payload = {"matrix": [[4, 1], [2, 3]]}
    response = client.post("/api/calculate", json=payload)
    assert response.status_code == 200
    data = response.get_json()

    assert data["size"] == 2
    eigenvalues = [pair["eigenvalue"]["real"] for pair in data["pairs"]]
    assert eigenvalues == pytest.approx([5.0, 2.0], abs=1e-8)
    assert data["properties"]["trace"] == pytest.approx(7.0)
    assert data["properties"]["determinant"] == pytest.approx(10.0)
    assert data["properties"]["max_residual"] < 1e-10
    assert "λ²" in data["characteristic_equation"]
    assert len(data["steps"]) == 5


def test_calculate_2x2_complex_eigenvalues(client):
    payload = {"matrix": [[0, -1], [1, 0]]}
    response = client.post("/api/calculate", json=payload)
    assert response.status_code == 200
    data = response.get_json()

    assert data["properties"]["has_complex"] is True
    imags = sorted([pair["eigenvalue"]["imag"] for pair in data["pairs"]])
    assert imags == pytest.approx([-1.0, 1.0], abs=1e-8)
    assert data["properties"]["max_residual"] < 1e-10


def test_calculate_3x3_matrix(client):
    payload = {"matrix": [[6, -1, 0], [0, 3, 2], [0, 0, 2]]}
    response = client.post("/api/calculate", json=payload)
    assert response.status_code == 200
    data = response.get_json()

    eigenvalues = [pair["eigenvalue"]["real"] for pair in data["pairs"]]
    assert eigenvalues == pytest.approx([6.0, 3.0, 2.0], abs=1e-8)
    assert "λ³" in data["characteristic_equation"]
    assert data["properties"]["max_residual"] < 1e-10


def test_calculate_4x4_5x5_and_larger_matrices(client):
    for n in (4, 5, 7):
        mat = np.diag(np.arange(1, n + 1, dtype=float))
        for i in range(n - 1):
            mat[i, i + 1] = 0.5
            mat[i + 1, i] = 0.5

        response = client.post("/api/calculate", json={"matrix": mat.tolist()})
        assert response.status_code == 200
        data = response.get_json()
        assert data["size"] == n
        assert len(data["pairs"]) == n
        assert data["properties"]["is_symmetric"] is True
        assert data["properties"]["max_residual"] < 1e-10


@pytest.mark.parametrize(
    "payload,expected_fragment",
    [
        ({}, "matrix"),
        ({"matrix": []}, "empty"),
        ({"matrix": [[5]]}, "at least 2"),
        ({"matrix": [[1, 2], [3]]}, "square"),
        ({"matrix": [[1, ""], [3, 4]]}, "empty"),
        ({"matrix": [[1, "abc"], [3, 4]]}, "finite numbers"),
    ],
)
def test_validation_errors(client, payload, expected_fragment):
    response = client.post("/api/calculate", json=payload)
    assert response.status_code == 400
    data = response.get_json()
    assert expected_fragment.lower() in data["error"].lower()


def test_calculate_general_complex_conjugate_2x2(client):
    # Eigenvalues are 2 + 3i and 2 - 3i
    payload = {"matrix": [[2, -3], [3, 2]]}
    response = client.post("/api/calculate", json=payload)
    assert response.status_code == 200
    data = response.get_json()

    assert data["properties"]["has_complex"] is True
    assert data["properties"]["trace"] == pytest.approx(4.0)
    assert data["properties"]["determinant"] == pytest.approx(13.0)
    reals = [pair["eigenvalue"]["real"] for pair in data["pairs"]]
    imags = sorted([pair["eigenvalue"]["imag"] for pair in data["pairs"]])
    assert reals == pytest.approx([2.0, 2.0], abs=1e-8)
    assert imags == pytest.approx([-3.0, 3.0], abs=1e-8)
    assert data["properties"]["max_residual"] < 1e-10
    assert any("i" in pair["eigenvalue"]["formatted"] for pair in data["pairs"])


def test_calculate_3x3_mixed_real_and_complex(client):
    # Eigenvalues: 5, +i, -i
    payload = {"matrix": [[0, -1, 0], [1, 0, 0], [0, 0, 5]]}
    response = client.post("/api/calculate", json=payload)
    assert response.status_code == 200
    data = response.get_json()

    assert data["properties"]["has_complex"] is True
    assert data["properties"]["max_residual"] < 1e-10
    formatted_vals = [pair["eigenvalue"]["formatted"] for pair in data["pairs"]]
    assert "5" in formatted_vals
    assert "i" in formatted_vals
    assert "-i" in formatted_vals


def test_calculate_4x4_complex_block_matrix(client):
    # Two rotation/scaling blocks -> complex eigenvalues 1±2i and -1±i
    payload = {
        "matrix": [
            [1, -2, 0, 0],
            [2, 1, 0, 0],
            [0, 0, -1, -1],
            [0, 0, 1, -1],
        ]
    }
    response = client.post("/api/calculate", json=payload)
    assert response.status_code == 200
    data = response.get_json()

    assert data["size"] == 4
    assert data["properties"]["has_complex"] is True
    assert data["properties"]["max_residual"] < 1e-10


def test_calculate_singular_and_defective_matrices(client):
    # Singular matrix: eigenvalues 5 and 0
    singular_res = client.post("/api/calculate", json={"matrix": [[1, 2], [2, 4]]})
    assert singular_res.status_code == 200
    s_data = singular_res.get_json()
    assert s_data["properties"]["determinant"] == pytest.approx(0.0, abs=1e-10)
    assert [p["eigenvalue"]["real"] for p in s_data["pairs"]] == pytest.approx([5.0, 0.0], abs=1e-8)

    # Defective matrix (repeated eigenvalue 2, geometric multiplicity 1)
    defective_res = client.post("/api/calculate", json={"matrix": [[2, 1], [0, 2]]})
    assert defective_res.status_code == 200
    d_data = defective_res.get_json()
    assert d_data["properties"]["is_diagonalizable"] is False


def test_production_defaults_and_security_headers(client):
    assert app.config["DEBUG"] is False
    response = client.get("/api/health")
    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert response.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
