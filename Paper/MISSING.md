# What is missing

Nothing was invented to fill these items. The authors removed the MISSING markers; the sections below are now empty headings in `sections/11_backmatter.tex`.

## Only the authors can supply

| Item | Where | Marker |
|---|---|---|
| Acknowledgements | end matter | empty heading: text, or delete the section |
| CRediT roles | end matter | empty heading: name and CRediT roles of each author |
| Repository or DOI of the data | Data availability | empty heading: statement with repository name and dataset DOI |

**Filled since the first draft.** Authors, emails and affiliation (from the authors). Funding: no specific grant (authors' answer). BCC 0.18.0, bpftrace 0.14.0, Ubuntu 22.04.5 LTS and the versions of xz, sort, Python and SQLite: read by the authors on the server after the runs, recorded in SOFTWARE_VERSIONS.md. Second machine: measured and added on 30 December 2026 (Section 7.7).

**On the AI declaration.** Removed from the manuscript at the authors' request. Elsevier's policy asks for a declaration when AI tools were used in writing (Claude was used for the text, the table and check scripts, the analysis code and the literature search); the authors decide how to meet it.

**Still open, not a marker.** The title page has no postal address (the authors shortened the affiliation to department, university and country); Elsevier asks for a full postal address for the corresponding author. Prafullata Kiran Auradkar has no email listed.

**Deposit** (for example on Zenodo): the code at the commit used; `results/main`, `results/main-reanalysis`, `results/addendum`, `results/services-boot3` to `results/services-boot5`, `results/kernel7`, `results/machine2` and `results/machine2-bcc` with all CSVs and state files; all three analysis plans; `AUDIT.md`; `Paper/`. `scripts/service_calibration.py` and `results/addendum/service_calibration.md`, the source of Table B.2, are **not committed yet**. Check the state files for host names or other private details first. Then add the data set to the references, marked [dataset].

**Statements now without a reference.** The reference list was cut to 34 published papers at the authors' request. The statements on which processors stop the counters in the handler (Sections 2, 7.7 and 8) rest on the source code of Linux 6.8, see EXTERNAL_SOURCES.md. Two more statements in the text rest on kernel sources that are no longer cited (see EXTERNAL_SOURCES.md): that kernel developers know the GHES handler runs on every counter interrupt and that Linux 7.0 made its check cheaper (Sections 3 and 7.6), and the name of the function `account_freq_event_nohz` in Linux 6.8 (Section 7.3). An editor may ask for a source.

## Reading still to do

According to `research.md`, these cited works were checked by abstract or search excerpt only. The paper uses them only for what those say. Read them before submission: Akiyama 2017, Weaver 2015, Sasongko 2023, Zaparanuks 2009, Weaver 2013, Mytkowicz 2009 and 2010, Burchell 2023, Xu 2019, Gottschall 2021, Ren 2010 and 2019, Kanev 2015, Bastian 2019, Tsafrir 2007, Mogul 1991, Behrens 2022, de Oliveira 2023, Volpert 2025, Georges 2007, Kalibera 2013, Curtsinger 2013, Hoefler 2015, Tullos 2021, Zhang 2016, Li 2014, Whitt 1993, Field 2007. Record only: Schuirmann 1987, Holm 1979.

## Added on 30 December 2026 with the AMD server: please check

- **To decide before the final version:** the AMD server ran Ubuntu kernel build 149 in the main run and build 163 in the 15 later boots. Table 1 names both builds; the sentence in Appendix A that explained the update was removed for now.
- The text of Sections 2, 4.6, 6.1, 6.4 and 7.7, the abstract, the discussion, the limitations and the conclusions was changed or written with Claude; so were `scripts/make_figures.py`, the diagrams and `scripts/counted_frames_model.py`. This belongs in the declaration on AI.
- The model with a counted cost per frame has seen the data it is judged on. A run on another AMD processor would test it.

## Not made

- **Graphical abstract**: optional, and Elsevier does not allow general-purpose generative AI to make it.
- **Competing interests**: go into Elsevier's declarations tool.
