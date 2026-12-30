# Submission checklist

State of 30 December 2026. "Checked" means by `make check` or by looking at the rendered pages.

| Requirement | State |
|---|---|
| Original research article, positioned against prior work and recent articles of the journal | Done: Section 3; one article of the journal cited |
| Title concise, no abbreviations or formulae | Done |
| Author names, affiliations, corresponding author, email | **Placeholder for the authors** |
| Abstract at most 250 words, no references, abbreviations avoided | Done: 249 words, checked |
| Keywords 1 to 7 | Done: 7, checked |
| Highlights 3 to 5, at most 85 characters | Done: 5, longest 83, checked. `submission/highlights.txt`; convert to Word if the system asks |
| Graphical abstract | Not applicable: optional, and generative AI may not make it |
| Sections numbered and referred to by number | Done, checked |
| Equations editable, numbered; appendix Eq. (B.1) | Done |
| Appendix as a separate document | Done: `appendix.tex` gives `appendix.pdf`; references between the two by `xr-hyper`, so `make` compiles both in turn |
| Tables editable, cited in order, captions, notes below, no vertical rules | Done: 13, plus A.1, A.2, B.1, B.2, checked |
| Figures cited in order, captions explain symbols | Done: 11, checked |
| Figures as separate vector files with embedded fonts | Done: `Figure_1.pdf` to `Figure_11.pdf`; 4, 5, 6, 8 and 11 have parts a and b |
| Figures readable without color | Series also differ by marker, line style or position. In the stacked bars (Figs. 5b, 8a, 10, 11a) the legend order gives the order of the segments; check a grayscale print |
| Consistent American English | Done: list of British forms, checked; no full spelling check |
| Inclusive language | Done |
| References numbered in order of first citation, both ways complete | Done: 34 published papers (14 journal, 20 conference), checked |
| DOIs wherever available | Done: 32, checked. Without one: Holm 1979 and Schroeder 2006 |
| Journal names abbreviated after ISO 4 | Done by hand; compare with the List of Title Word Abbreviations |
| Preprints marked; software cited | No preprints, technical reports, web pages or code repositories are cited, by decision of the authors. Tools such as perf, BCC and bpftrace are named with versions and not cited. Two statements about the kernel now have no reference (see MISSING.md) |
| Data set cited and marked [dataset] | **Open**: needs the DOI |
| Acknowledgements, CRediT, funding | Funding written; **acknowledgements and CRediT are empty headings** |
| Data availability | **Empty heading**: statement and DOI to be written by the authors |
| Declaration on generative AI, directly before the references | **Removed at the authors' request**; the journal's policy asks for one when AI was used (see MISSING.md) |
| Competing interests | **Authors**: Elsevier's declarations tool; not in the manuscript |
| LaTeX sources in one flat folder | Done: `submission/` compiles on its own |
| PDF without errors, undefined references or lines over the margin | Done, checked |

## For the authors

- [ ] Fill the empty end-matter sections, then run `make`, `make check` and `make package`
- [ ] Read the paper in full; all authors approve it
- [ ] Read the works listed in MISSING.md
- [ ] Deposit data and code, add the DOI and the [dataset] reference
- [ ] Commit `scripts/service_calibration.py` and its result before the deposit
- [ ] Read the live Guide for Authors again (see JOURNAL_REQUIREMENTS.md)
- [ ] Complete the competing-interests declaration
- [ ] Decide on open access; if chosen, settle who pays the publication charge
- [ ] Optional: let Elsevier post a preprint on SSRN
- [ ] Confirm that the paper is not under review elsewhere
- [ ] Upload: `.tex`, `.bbl`, `.bib`, `.bst`, `.cls` as Manuscript, figures as Figure, highlights as Highlights, `appendix.pdf` (or its sources) as supplementary material or appendix as the system asks
