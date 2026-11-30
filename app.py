"""Flask backend and NumPy computation engine for the Eigenvalue and Eigenvector Calculator."""

from __future__ import annotations

import math
import os
from typing import Any

import numpy as np
from flask import Flask, jsonify, render_template, request
from werkzeug.middleware.proxy_fix import ProxyFix

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

IS_DEBUG = os.environ.get("FLASK_DEBUG", "false").strip().lower() in ("1", "true", "yes")
app.config.update(
    DEBUG=IS_DEBUG,
    JSON_SORT_KEYS=False,
    MAX_CONTENT_LENGTH=1 * 1024 * 1024,  # 1 MB request payload limit
    SEND_FILE_MAX_AGE_DEFAULT=0 if IS_DEBUG else 3600,
)

MIN_MATRIX_SIZE = 2
MAX_MATRIX_SIZE = 20
ZERO_TOL = 1e-10

SUPERSCRIPTS = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def _to_superscript(exp: int) -> str:
    """Convert an integer exponent to Unicode superscript characters."""
    return str(exp).translate(SUPERSCRIPTS)


def _clean_real(value: float, tol: float = ZERO_TOL) -> float:
    """Clamp near-zero floating-point noise to exact 0.0."""
    return 0.0 if abs(value) < tol else float(value)


def _format_number(value: float, decimals: int = 4) -> str:
    """Format a real float cleanly without trailing zeros or '-0'."""
    cleaned = _clean_real(value)
    if cleaned == 0.0:
        return "0"
    if abs(cleaned - round(cleaned)) < 1e-9:
        return str(int(round(cleaned)))
    text = f"{cleaned:.{decimals}f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def _format_complex(value: complex, decimals: int = 4) -> str:
    """Format a complex or real scalar cleanly as a mathematical string."""
    re = _clean_real(float(np.real(value)))
    im = _clean_real(float(np.imag(value)))
    if im == 0.0:
        return _format_number(re, decimals)

    im_abs = abs(im)
    im_str = "" if abs(im_abs - 1.0) < 1e-9 else _format_number(im_abs, decimals)
    sign = "+" if im > 0 else "-"
    if re == 0.0:
        return f"-{im_str}i" if im < 0 else f"{im_str}i"
    return f"{_format_number(re, decimals)} {sign} {im_str}i"


def _serialize_scalar(value: complex) -> dict[str, Any]:
    """Serialize a scalar (real or complex) into a JSON-friendly dictionary."""
    re = _clean_real(float(np.real(value)))
    im = _clean_real(float(np.imag(value)))
    is_complex = im != 0.0
    return {
        "real": round(re, 10),
        "imag": round(im, 10),
        "is_complex": is_complex,
        "formatted": _format_complex(complex(re, im)),
        "magnitude": round(float(abs(complex(re, im))), 10),
    }


def _orient_vector(vec: np.ndarray) -> np.ndarray:
    """Normalize a vector to unit length and give its first significant component a positive real sign."""
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm

    for entry in vec:
        if abs(entry) > 1e-8:
            if abs(np.imag(entry)) < ZERO_TOL and np.real(entry) < 0:
                vec = -vec
            elif abs(np.imag(entry)) >= ZERO_TOL and np.real(entry) < -1e-8:
                vec = -vec
            break
    return vec


def _format_matrix_inline(mat: np.ndarray) -> str:
    """Format a small 2D matrix into a readable multi-line bracket representation."""
    rows = []
    for row in mat:
        formatted_entries = [_format_number(float(val), 4) for val in row]
        rows.append("[ " + "  ".join(f"{item:>8}" for item in formatted_entries) + " ]")
    return "\n".join(rows)


def _format_characteristic_equation(coeffs: np.ndarray) -> str:
    """Build a human-readable characteristic equation string from monic polynomial coefficients."""
    degree = len(coeffs) - 1
    if degree <= 0 or not np.all(np.isfinite(coeffs)):
        return "det(λI - A) = 0"

    terms: list[str] = []
    for idx, raw_c in enumerate(coeffs):
        power = degree - idx
        c = _clean_real(float(raw_c), tol=1e-9)
        if c == 0.0 and power < degree:
            continue

        abs_c = abs(c)
        sign = "-" if c < 0 else "+"

        if power == 0:
            coeff_str = _format_number(abs_c, 4)
            var_str = ""
        else:
            coeff_str = "" if abs(abs_c - 1.0) < 1e-9 else _format_number(abs_c, 4)
            var_str = "λ" if power == 1 else f"λ{_to_superscript(power)}"

        term_body = f"{coeff_str}{var_str}"
        if not terms:
            terms.append(f"-{term_body}" if c < 0 else term_body)
        else:
            terms.append(f"{sign} {term_body}")

    lhs = " ".join(terms) if terms else "0"
    return f"{lhs} = 0"


def _validate_matrix_payload(payload: Any) -> tuple[np.ndarray | None, dict[str, Any] | None]:
    """Validate incoming JSON matrix payload and return a NumPy float64 matrix or an error dict."""
    if not isinstance(payload, dict) or "matrix" not in payload:
        return None, {
            "error": "Invalid request payload. Please send a JSON object containing a 'matrix' field.",
            "invalid_cells": [],
        }

    raw_matrix = payload["matrix"]
    if not isinstance(raw_matrix, list) or len(raw_matrix) == 0:
        return None, {
            "error": "Matrix cannot be empty. Please choose a matrix size and enter numeric values.",
            "invalid_cells": [],
        }

    n = len(raw_matrix)
    if n < MIN_MATRIX_SIZE:
        return None, {
            "error": f"Matrix size must be at least {MIN_MATRIX_SIZE}×{MIN_MATRIX_SIZE}.",
            "invalid_cells": [],
        }
    if n > MAX_MATRIX_SIZE:
        return None, {
            "error": f"Matrix size {n}×{n} exceeds the maximum supported size of {MAX_MATRIX_SIZE}×{MAX_MATRIX_SIZE}.",
            "invalid_cells": [],
        }

    parsed = np.zeros((n, n), dtype=np.float64)
    invalid_cells: list[dict[str, Any]] = []

    for r_idx, row in enumerate(raw_matrix):
        if not isinstance(row, list) or len(row) != n:
            return None, {
                "error": f"Matrix must be square ({n}×{n}). Row {r_idx + 1} has {len(row) if isinstance(row, list) else 'invalid'} entries.",
                "invalid_cells": [],
            }
        for c_idx, cell in enumerate(row):
            if isinstance(cell, bool) or cell is None or str(cell).strip() == "":
                invalid_cells.append({"row": r_idx, "col": c_idx, "reason": "empty"})
                continue
            try:
                val = float(cell)
            except (TypeError, ValueError):
                invalid_cells.append({"row": r_idx, "col": c_idx, "reason": "non-numeric"})
                continue
            if not math.isfinite(val):
                invalid_cells.append({"row": r_idx, "col": c_idx, "reason": "non-finite"})
                continue
            parsed[r_idx, c_idx] = val

    if invalid_cells:
        first = invalid_cells[0]
        count = len(invalid_cells)
        cell_label = f"row {first['row'] + 1}, column {first['col'] + 1}"
        if first["reason"] == "empty":
            msg = f"Please fill in all matrix entries ({count} empty cell{'s' if count > 1 else ''}, starting at {cell_label})."
        else:
            msg = f"All matrix entries must be valid finite numbers (check {cell_label})."
        return None, {"error": msg, "invalid_cells": invalid_cells}

    return parsed, None


def _build_calculation_steps(
    matrix: np.ndarray,
    eigvals: np.ndarray,
    eigvecs: np.ndarray,
    char_eq: str,
    trace_val: float,
    det_val: float,
    is_symmetric: bool,
    residuals: list[float],
) -> list[dict[str, str]]:
    """Generate clear mathematical calculation steps tailored to the matrix dimension."""
    n = matrix.shape[0]
    steps: list[dict[str, str]] = []

    if n == 2:
        a, b = matrix[0, 0], matrix[0, 1]
        c, d = matrix[1, 0], matrix[1, 1]
        discriminant = trace_val ** 2 - 4.0 * det_val

        steps.append({
            "step": "1",
            "title": "Compute Matrix Invariants (Trace & Determinant)",
            "description": "For a 2×2 matrix A, the trace and determinant directly determine the characteristic quadratic polynomial.",
            "math": (
                f"tr(A) = a₁₁ + a₂₂ = {_format_number(a)} + {_format_number(d)} = {_format_number(trace_val)}\n"
                f"det(A) = a₁₁a₂₂ - a₁₂a₂₁ = ({_format_number(a)})({_format_number(d)}) - ({_format_number(b)})({_format_number(c)}) = {_format_number(det_val)}"
            ),
        })

        steps.append({
            "step": "2",
            "title": "Form the Characteristic Equation det(λI - A) = 0",
            "description": "Substitute tr(A) and det(A) into λ² - tr(A)λ + det(A) = 0.",
            "math": f"{char_eq}",
        })

        disc_str = _format_number(discriminant)
        steps.append({
            "step": "3",
            "title": "Solve for Eigenvalues Using the Quadratic Formula",
            "description": (
                "Compute the discriminant Δ = tr(A)² - 4·det(A). "
                + ("Since Δ < 0, the eigenvalues form a complex conjugate pair." if discriminant < -ZERO_TOL else "Since Δ ≥ 0, both eigenvalues are real.")
            ),
            "math": (
                f"Δ = ({_format_number(trace_val)})² - 4({_format_number(det_val)}) = {disc_str}\n"
                f"λ₁ = {_format_complex(eigvals[0])},   λ₂ = {_format_complex(eigvals[1])}"
            ),
        })

        eigvec_lines = []
        for idx, (lam, vec) in enumerate(zip(eigvals, eigvecs.T), start=1):
            vec_str = ", ".join(_format_complex(x) for x in vec)
            if abs(np.imag(lam)) < ZERO_TOL:
                shifted = matrix - np.real(lam) * np.eye(2)
                eigvec_lines.append(
                    f"For λ{idx} = {_format_complex(lam)}:\n"
                    f"  A - λ{idx}I =\n{_format_matrix_inline(shifted)}\n"
                    f"  Unit eigenvector v{idx} = [ {vec_str} ]ᵀ"
                )
            else:
                eigvec_lines.append(f"For λ{idx} = {_format_complex(lam)}:  v{idx} = [ {vec_str} ]ᵀ")

        steps.append({
            "step": "4",
            "title": "Solve (A - λᵢI)vᵢ = 0 for Each Eigenvector",
            "description": "For each eigenvalue λᵢ, find a non-zero vector in the null space of (A - λᵢI) and normalize it to unit length.",
            "math": "\n\n".join(eigvec_lines),
        })
    elif n == 3:
        p1 = trace_val
        p2 = 0.5 * (trace_val ** 2 - float(np.trace(matrix @ matrix)))
        steps.append({
            "step": "1",
            "title": "Compute Principal Matrix Invariants",
            "description": "Compute the trace, second invariant p₂ = ½(tr(A)² - tr(A²)), and determinant of the 3×3 matrix A.",
            "math": (
                f"tr(A) = {_format_number(p1)}\n"
                f"p₂ = ½(tr(A)² - tr(A²)) = {_format_number(p2)}\n"
                f"det(A) = {_format_number(det_val)}"
            ),
        })
        steps.append({
            "step": "2",
            "title": "Construct the Cubic Characteristic Equation",
            "description": "Expand det(λI - A) = λ³ - tr(A)λ² + p₂λ - det(A) = 0.",
            "math": f"{char_eq}",
        })
        lam_summary = ",   ".join(f"λ{i + 1} = {_format_complex(lam)}" for i, lam in enumerate(eigvals))
        solver_note = "symmetric tridiagonal QR (numpy.linalg.eigh)" if is_symmetric else "Francis QR / Schur algorithm (numpy.linalg.eig)"
        steps.append({
            "step": "3",
            "title": "Compute Eigenvalues via NumPy",
            "description": f"Solve the characteristic roots numerically using {solver_note}.",
            "math": lam_summary,
        })
        vec_lines = []
        for i, (lam, vec) in enumerate(zip(eigvals, eigvecs.T), start=1):
            vec_str = ", ".join(_format_complex(x) for x in vec)
            vec_lines.append(f"λ{i} = {_format_complex(lam)}  ⇒  v{i} = [ {vec_str} ]ᵀ")
        steps.append({
            "step": "4",
            "title": "Compute Null-Space Eigenvectors (A - λᵢI)vᵢ = 0",
            "description": "Determine each unit eigenvector satisfying Avᵢ = λᵢvᵢ.",
            "math": "\n".join(vec_lines),
        })
    else:
        sym_label = "Symmetric (real orthogonal eigenbasis)" if is_symmetric else "General square matrix"
        steps.append({
            "step": "1",
            "title": f"Analyze {n}×{n} Matrix Properties",
            "description": f"Classify the {n}×{n} input matrix and evaluate fundamental spectral invariants.",
            "math": (
                f"Dimension: {n}×{n} ({sym_label})\n"
                f"tr(A) = {_format_number(trace_val)},   det(A) = {_format_number(det_val)}"
            ),
        })
        steps.append({
            "step": "2",
            "title": f"Characteristic Polynomial (Degree {n})",
            "description": (
                "Compute coefficients of det(λI - A) = 0 from the matrix eigenvalues via numpy.poly."
                if n <= 8
                else f"Degree-{n} characteristic polynomial det(λI - A) = 0 (showing symbolic equation for clarity)."
            ),
            "math": char_eq if n <= 8 else f"det(λI - A) = 0  (degree {n} polynomial with {n} roots in ℂ)",
        })
        solver_name = "numpy.linalg.eigh (symmetric QR/divide-and-conquer)" if is_symmetric else "numpy.linalg.eig (LAPACK Hessenberg-QR / Schur)"
        lam_preview = "\n".join(f"λ{i + 1} = {_format_complex(lam)}" for i, lam in enumerate(eigvals))
        steps.append({
            "step": "3",
            "title": "Compute All Eigenvalues Using NumPy",
            "description": f"Factorize A using {solver_name} for high numerical stability on {n}×{n} matrices.",
            "math": lam_preview,
        })
        vec_preview = "\n".join(
            f"v{i + 1} (for λ{i + 1} = {_format_complex(lam)}): [ "
            + ", ".join(_format_complex(x) for x in vec)
            + " ]ᵀ"
            for i, (lam, vec) in enumerate(zip(eigvals, eigvecs.T))
        )
        steps.append({
            "step": "4",
            "title": "Extract Unit Eigenvectors",
            "description": "Compute normalized eigenvectors corresponding to each eigenvalue from (A - λᵢI)vᵢ = 0.",
            "math": vec_preview,
        })

    max_res = max(residuals) if residuals else 0.0
    eig_sum = complex(np.sum(eigvals))
    eig_prod = complex(np.prod(eigvals))
    steps.append({
        "step": "5",
        "title": "Verify Eigenvalue Identities & Residuals",
        "description": "Confirm Avᵢ = λᵢvᵢ and verify the spectral sum (trace) and product (determinant) laws.",
        "math": (
            f"Σ λᵢ = {_format_complex(eig_sum)}  ≈  tr(A) = {_format_number(trace_val)}\n"
            f"Π λᵢ = {_format_complex(eig_prod)}  ≈  det(A) = {_format_number(det_val)}\n"
            f"Max residual max‖Avᵢ - λᵢvᵢ‖₂ = {max_res:.2e}"
        ),
    })

    return steps


def compute_eigen_analysis(matrix: np.ndarray) -> dict[str, Any]:
    """Run full eigenvalue/eigenvector analysis and step generation for a square NumPy matrix."""
    n = matrix.shape[0]
    is_symmetric = bool(np.allclose(matrix, matrix.T, rtol=1e-9, atol=1e-12))

    if is_symmetric:
        raw_vals, raw_vecs = np.linalg.eigh(matrix)
        order = np.argsort(-raw_vals)
    else:
        raw_vals, raw_vecs = np.linalg.eig(matrix)
        order = sorted(
            range(n),
            key=lambda i: (-round(float(np.real(raw_vals[i])), 9), -round(float(np.imag(raw_vals[i])), 9)),
        )

    eigvals = raw_vals[order].astype(np.complex128)
    eigvecs = raw_vecs[:, order].astype(np.complex128)

    # Orient each eigenvector consistently
    for idx in range(n):
        eigvecs[:, idx] = _orient_vector(eigvecs[:, idx])

    trace_val = float(np.trace(matrix))
    det_val = float(np.linalg.det(matrix))
    rank_val = int(np.linalg.matrix_rank(matrix))
    vec_rank = int(np.linalg.matrix_rank(eigvecs))
    is_diagonalizable = vec_rank == n
    spectral_radius = float(np.max(np.abs(eigvals)))

    coeffs = np.poly(matrix)
    char_eq = _format_characteristic_equation(coeffs)

    pairs: list[dict[str, Any]] = []
    residuals: list[float] = []
    has_complex = False

    for idx in range(n):
        lam = eigvals[idx]
        vec = eigvecs[:, idx]
        residual = float(np.linalg.norm(matrix @ vec - lam * vec))
        residuals.append(residual)

        lam_data = _serialize_scalar(lam)
        vec_data = [_serialize_scalar(entry) for entry in vec]
        if lam_data["is_complex"] or any(v["is_complex"] for v in vec_data):
            has_complex = True

        pairs.append({
            "index": idx + 1,
            "eigenvalue": lam_data,
            "eigenvector": vec_data,
            "residual": residual,
            "residual_formatted": f"{residual:.2e}",
        })

    steps = _build_calculation_steps(
        matrix=matrix,
        eigvals=eigvals,
        eigvecs=eigvecs,
        char_eq=char_eq,
        trace_val=trace_val,
        det_val=det_val,
        is_symmetric=is_symmetric,
        residuals=residuals,
    )

    return {
        "size": n,
        "matrix": [[_clean_real(float(v)) for v in row] for row in matrix],
        "properties": {
            "trace": round(_clean_real(trace_val), 10),
            "trace_formatted": _format_number(trace_val),
            "determinant": round(_clean_real(det_val), 10),
            "determinant_formatted": _format_number(det_val),
            "spectral_radius": round(spectral_radius, 10),
            "spectral_radius_formatted": _format_number(spectral_radius),
            "rank": rank_val,
            "is_symmetric": is_symmetric,
            "is_diagonalizable": is_diagonalizable,
            "has_complex": has_complex,
            "max_residual": max(residuals) if residuals else 0.0,
            "max_residual_formatted": f"{(max(residuals) if residuals else 0.0):.2e}",
        },
        "characteristic_equation": char_eq,
        "pairs": pairs,
        "steps": steps,
    }


@app.after_request
def add_security_headers(response):
    """Apply basic security headers suitable for public deployment."""
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


@app.route("/")
def index():
    """Render the Eigenvalue and Eigenvector Calculator single-page dashboard."""
    return render_template("index.html")


@app.route("/api/health", methods=["GET"])
def health_check():
    """Health check endpoint confirming Flask and NumPy availability."""
    return jsonify({"status": "ok", "numpy_version": np.__version__})


@app.errorhandler(413)
def payload_too_large(_exc):
    """Return a clean JSON error if a request payload exceeds MAX_CONTENT_LENGTH."""
    return jsonify({
        "error": "Request payload is too large. Please keep matrix entries concise.",
        "invalid_cells": [],
    }), 413


@app.route("/api/calculate", methods=["POST"])
def calculate():
    """Validate matrix input and return eigenvalues, eigenvectors, characteristic equation, and steps."""
    payload = request.get_json(silent=True)
    matrix, err = _validate_matrix_payload(payload)
    if err is not None:
        return jsonify(err), 400

    assert matrix is not None
    try:
        result = compute_eigen_analysis(matrix)
        return jsonify(result), 200
    except np.linalg.LinAlgError as exc:
        return jsonify({
            "error": f"NumPy could not converge on this matrix: {exc}",
            "invalid_cells": [],
        }), 422
    except Exception as exc:  # pragma: no cover - defensive fallback
        return jsonify({
            "error": f"Unexpected calculation error: {exc}",
            "invalid_cells": [],
        }), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    host = os.environ.get("HOST", "0.0.0.0")
    app.run(host=host, port=port, debug=IS_DEBUG)
