"""Build script to compile projet/slides/slides.html into rendu/slides.pdf."""

import os
import shutil
import subprocess
import sys
from pathlib import Path


# Function for locating a Chromium-based browser for headless PDF export
# Input: none
# Output: path to Chrome or Edge executable as a string
def find_browser_executable():
    # Common Windows, macOS, and Linux browser paths
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("msedge"),
    ]
    for path in candidates:
        if path and os.path.exists(path):
            return path
    raise FileNotFoundError(
        "No Chromium-based browser (Chrome or Edge) found for PDF export."
    )


# Function for exporting the HTML slide deck to a 16:9 PDF file
# Input: path to source HTML file and path to target PDF file
# Output: path to the generated PDF file
def export_slides_to_pdf(html_path, pdf_path):
    browser = find_browser_executable()
    html_uri = Path(html_path).resolve().as_uri()
    pdf_abs = str(Path(pdf_path).resolve())

    # Ensure output directory exists
    Path(pdf_abs).parent.mkdir(parents=True, exist_ok=True)

    # Run browser in headless mode to print exact @page 16:9 slides
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_abs}",
        html_uri,
    ]
    subprocess.run(cmd, check=True)
    return pdf_abs


if __name__ == "__main__":
    # Resolve repository root from this script location (projet/slides/build_slides.py)
    repo_root = Path(__file__).resolve().parents[2]
    source_html = repo_root / "projet" / "slides" / "slides.html"
    output_pdf = repo_root / "rendu" / "slides.pdf"

    if not source_html.exists():
        print(f"Error: source file not found: {source_html}", file=sys.stderr)
        sys.exit(1)

    generated = export_slides_to_pdf(source_html, output_pdf)
    size_kb = os.path.getsize(generated) / 1024
    print(f"Successfully generated {generated} ({size_kb:.1f} KB)")
