# Presentation slides

[`rendu/slides.pdf`](../../rendu/slides.pdf) is an eight-page English presentation for the five-minute oral specified in the [project statement](https://learning.devinci.fr/mod/resource/view.php?id=333061). It uses one serif typeface, a restrained color palette in the plots, and short figure captions. Team names appear on the cover; no slide assigns a speaker.

The nine slide figures are drawn from the twelve saved Plotly outputs in the executed notebook. Rebuild them and the PDF from the repository root:

```bash
python projet/slides/build_figures.py
python projet/slides/build_slides.py
```

Edit [`slides.html`](slides.html) for layout or text. The suggested speaking order is in [`SPEAKER_NOTES.md`](SPEAKER_NOTES.md). The notebook demo and Q&A follow the presentation; every member should be ready to answer questions.
