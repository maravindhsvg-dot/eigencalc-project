# Eigenvalue and Eigenvector Calculator

A modern, full-stack mathematical web application for computing **eigenvalues**, **eigenvectors**, **characteristic equations**, and **step-by-step derivations** for square matrices of any size ($2 \times 2$, $3 \times 3$, $4 \times 4$, $5 \times 5$, and larger).

Built with **Python Flask** and **NumPy** on the backend, and **HTML5, CSS3, and Vanilla JavaScript** on the frontend.

---

## Features

- **Any Square Matrix Size**: Quick presets for $2 \times 2$, $3 \times 3$, $4 \times 4$, and $5 \times 5$, plus custom square dimensions ($6 \times 6$ and larger).
- **Dynamic Matrix Grid**: Automatically generates bracketed, responsive matrix input cells for the selected size.
- **NumPy-Powered Linear Algebra**: Accurate computation of real and complex eigenvalues and unit eigenvectors using `numpy.linalg.eig` (and `numpy.linalg.eigh` for symmetric matrices).
- **Characteristic Equation & Calculation Steps**: Displays the characteristic polynomial $\det(\lambda I - A) = 0$ and step-by-step mathematical walkthroughs (including exact quadratic steps for $2 \times 2$, principal invariants for $3 \times 3$, and QR/Schur reduction summaries for $n \ge 4$).
- **Verification & Matrix Metrics**: Shows trace, determinant, spectral radius, symmetry/diagonalizability check, and per-pair verification residuals $\|A\mathbf{v}_i - \lambda_i\mathbf{v}_i\|_2$.
- **Smart Helpers**: Example Matrix loader (curated matrices for each size), Clear Matrix button, and inline cell-level validation with friendly error messages.
- **Educational & Project Sections**: Includes Project Introduction, How It Works, Mathematical Formula reference, an interactive **Project Team Members** section with four editable names (persisted in browser `localStorage`), and a responsive footer.

---

## Project Structure

```text
eigenvalue_eigenvalue_project/
├── app.py                  # Flask server, API endpoints, and NumPy linear algebra engine
├── gunicorn.conf.py        # Production Gunicorn server config (binds 0.0.0.0:$PORT)
├── Procfile                # Process declaration for PaaS deployment (web: gunicorn app:app)
├── requirements.txt        # Python dependencies (Flask, NumPy, Gunicorn, pytest)
├── README.md               # Setup, local run, and Render deployment instructions
├── .gitignore              # Excludes virtualenvs and Python cache files
├── static/
│   ├── css/
│   │   └── style.css       # Dark navy & purple gradient theme, animations, responsive styles
│   └── js/
│       └── app.js          # Dynamic matrix grid, API integration, validation, editable team names
├── templates/
│   └── index.html          # Main application dashboard and educational sections
└── tests/
    ├── conftest.py         # Pytest path setup
    └── test_app.py         # Automated backend & API test suite
```

---

## Prerequisites

- **Python 3.10+** (recommended Python 3.11 or 3.12)
- **pip** (Python package manager)

---

## Installation & Setup

1. **Open a terminal** in the project folder:
   ```bash
   cd path/to/eigenvalue_eigenvalue_project
   ```

2. **(Recommended) Create and activate a virtual environment:**
   - **Windows (PowerShell):**
     ```powershell
     python -m venv .venv
     .\.venv\Scripts\Activate.ps1
     ```
   - **macOS / Linux:**
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```

3. **Install required dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

---

## Running the Application

Start the Flask development server:

```bash
python app.py
```

By default, the app runs at:

- **http://127.0.0.1:5000**

Open that URL in your browser to use the **Eigenvalue and Eigenvector Calculator**.

---

## Running Tests

Run the automated test suite with `pytest`:

```bash
pytest -v
```

---

## Deploying to Render

1. Push this project to a GitHub/GitLab repository (`.gitignore` excludes `.venv/` and caches).
2. In the Render dashboard, create a new **Web Service** connected to your repository with **Runtime: Python 3**.
3. Configure the exact commands:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
4. Render automatically provides the `PORT` environment variable, which `gunicorn.conf.py` (and `app.py`) binds to on `0.0.0.0`.

