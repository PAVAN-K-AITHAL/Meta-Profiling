# Submission checklist

State of 18 December 2026. "Checked" means by `make check` or by looking at the rendered pages.

| Requirement | State |
|---|---|
| Original research article, positioned against prior work and recent articles of the journal | Done: Section 3; three articles of the journal cited |
| Title concise, no abbreviations or formulae | Done |
| Author names, affiliations, corresponding author, email | **Placeholder for the authors** |
| Abstract at most 250 words, no references, abbreviations avoided | Done: 241 words, checked |
| Keywords 1 to 7 | Done: 7, checked |
| Highlights 3 to 5, at most 85 characters | Done: 5, longest 76, checked. `submission/highlights.txt`; convert to Word if the system asks |
| Graphical abstract | Not applicable: optional, and generative AI may not make it |
| Sections numbered and referred to by number | Done, checked |
| Equations editable, numbered; appendix Eq. (B.1) | Done |
| Tables editable, cited in order, captions, notes below, no vertical rules | Done: 11, plus A.1, A.2, B.1, B.2, checked |
| Figures cited in order, captions explain symbols | Done: 10, checked |
| Figures as separate vector files with embedded fonts | Done: `Figure_1.pdf` to `Figure_10.pdf`; 4 and 5 have parts a and b |
| Figures readable without color | Series also differ by marker, line style or position. In the stacked bars (Figs. 4b, 7, 10) the legend order gives the order of the segments; check a grayscale print |
| Consistent American English | Done: list of British forms, checked; no full spelling check |
| Inclusive language | Done |
| References numbered in order of first citation, both ways complete | Done: 51, checked |
| DOIs wherever available | Done: 47, checked. Without one: Holm 1979, two USENIX papers and the CERN report by Bitzes and Nowak |
| Journal names abbreviated after ISO 4 | Done by hand; compare with the List of Title Word Abbreviations |
| Preprints marked; software cited | One preprint (PonyTail), marked. **Deviation, by decision of the authors:** software, kernel sources and web pages are named in the text with versions and not cited, and there are no URLs. The guide asks for software citations, so an editor may request them |
| Data set cited and marked [dataset] | **Open**: needs the DOI |
| Acknowledgements, CRediT, funding | **Placeholder for the authors** |
| Data availability | Statement written; **DOI is a placeholder** |
| Declaration on generative AI, directly before the references | Standard wording; **tool and reason to be completed truthfully** (see MISSING.md) |
| Competing interests | **Authors**: Elsevier's declarations tool; not in the manuscript |
| LaTeX sources in one flat folder | Done: `submission/` compiles on its own |
| PDF without errors, undefined references or lines over the margin | Done, checked |

## For the authors

- [ ] Replace every red item and every `[MISSING: ...]`, then run `make`, `make check` and `make package`
- [ ] Read the paper in full; all authors approve it
- [ ] Read the works listed in MISSING.md
- [ ] Deposit data and code, add the DOI and the [dataset] reference
- [ ] Commit `scripts/service_calibration.py` and its result before the deposit
- [ ] Read the live Guide for Authors again (see JOURNAL_REQUIREMENTS.md)
- [ ] Complete the competing-interests declaration
- [ ] Decide on open access; if chosen, settle who pays the publication charge
- [ ] Optional: let Elsevier post a preprint on SSRN
- [ ] Confirm that the paper is not under review elsewhere
- [ ] Upload: `.tex`, `.bbl`, `.bib`, `.bst`, `.cls` as Manuscript, figures as Figure, highlights as Highlights
