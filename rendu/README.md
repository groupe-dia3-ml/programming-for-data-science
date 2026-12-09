# Final Deliverables Folder (`rendu/`)

This folder holds the **official team deliverables** to upload to **DVLC** before the last lab session.

---

## Required Files

| File | Required | Status | Description |
| --- | :---: | :---: | --- |
| [`notebook.ipynb`](notebook.ipynb) | Mandatory | Completed & executed (self-contained) | Complete KDD notebook (header with all 6 team members + GitHub link, modular documented functions, Markdown explanations for every indicator, single `if __name__ == "__main__":` block). |
| [`slides.pdf`](slides.pdf) | Mandatory | Completed (8 slides) | Five-minute presentation built with `python projet/slides/build_figures.py` then `python projet/slides/build_slides.py` (see [`projet/slides/README.md`](../projet/slides/README.md)). |
| [`dashboard.html`](dashboard.html) | Strongly recommended | Generated (offline HTML proof ready) | Self-contained monochrome figure report with eight interactive plots covering all four queries and the tourism bonus. |

---

## Pre-Submission Verification Checklist

- [ ] `notebook.ipynb` runs top-to-bottom without errors (uses local data files in `projet/data/` or auto-downloads if absent).
- [ ] Every function has `# Function ...`, `# Input: ...`, `# Output: ...` comments (`-2 pts` penalty if missing).
- [ ] Every dropped column and cleaning decision is justified in Markdown (`-2 pts` penalty if missing).
- [ ] Every indicator (Queries 1 to 4 + Tourism Bonus) has a dedicated Markdown explanation cell (calculation, meaning, interpretation; `-2 pts` penalty if missing).
- [ ] The Dash dashboard displays all 6 team member names (`Maxime Laurent`, `Louis Le Forestier`, `Baptiste Noailhac`, `Romain Thepaut`, `Fabien Ramel`, `Rayan Iguercha`) and both dataset names.
- [ ] `dashboard.html` opens cleanly offline with all interactive Plotly charts.
- [ ] GitHub repository `https://github.com/groupe-dia3-ml/programming-for-data-science` is set to **Public** (`[1 pt]`) with an up-to-date `README.md`.
- [ ] Rename the notebook and slide PDF for upload as `familyNameLeader notebook.ipynb` and `familyNameLeader slides.pdf`, as required by the project statement.
- [ ] All 6 team members are prepared and present for the **5-minute group presentation, notebook demo and Q&A** (`-8 pts` penalty if any member is absent).
