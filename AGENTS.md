# Programming in Data Science project

This repository contains the final shark-incident KDD project and its DVLC deliverables.

## Run and verify

- Set up the environment using `REQUIREMENTS.md`.
- Run `rendu/notebook.ipynb` from top to bottom before updating any derived figure or claim.
- Rebuild the saved notebook figures with `python projet/slides/build_figures.py`, then the slide PDF with `python projet/slides/build_slides.py`. Inspect all pages and check links with `pdfinfo -url rendu/slides.pdf`.
- Run `python -m unittest discover -s tests` for the data-analysis checks. Check the notebook outputs and the dashboard HTML before submission.

## Conventions and pitfalls

- Keep slide numbers and data claims consistent with the executed notebook.
- The oral presentation is five minutes, followed by a notebook demo and Q&A.
- Use the leader-family-name filenames specified in the project statement when uploading the notebook and slide PDF. The short names in `rendu/` are working filenames.
