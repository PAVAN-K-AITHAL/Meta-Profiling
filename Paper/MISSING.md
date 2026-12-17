# What is missing

Each item is marked MISSING in the manuscript. Nothing was invented to fill it.

## Only the authors can supply

| Item | Where | Marker |
|---|---|---|
| Author names, order | title page | MISSING: first author; MISSING: second author |
| Email of the corresponding author | title page | MISSING@institution.example |
| Affiliations with full address | title page | MISSING: institution; MISSING: street address; MISSING: city; MISSING: postcode; MISSING: country |
| Acknowledgements | end matter | MISSING: acknowledgements, or delete this section |
| CRediT roles | end matter | MISSING: name and CRediT roles of each author |
| Funding | end matter | MISSING: funding statement. If there was none, use: |
| Declaration on AI | end matter | MISSING: name of tool or service; MISSING: reason |

**On the AI declaration.** An AI assistant (Claude, through Claude Code) drafted this manuscript and searched the literature, and was used on the analysis code. The policy covers such use, so the statement has to be completed truthfully and not deleted.

## Facts not recorded in the repository

| Item | Where | Marker | How to get it |
|---|---|---|---|
| Version of BCC | Table 1 | MISSING: version | `dpkg -l | grep bpfcc` on the server |
| Version of bpftrace | Table 1 | MISSING: version | `bpftrace --version` |
| Distribution and versions of xz, sort, Python and SQLite used in `heldout` | Section 6.2 | MISSING: distribution release and package versions | `cat /etc/os-release`; `xz --version`; `sort --version`; `python3 -VV`; `python3 -c "import sqlite3; print(sqlite3.sqlite_version)"` (only if no update was installed since) |

## Data

| Item | Where | Marker |
|---|---|---|
| DOI of the deposited data | Data availability | MISSING: repository name and dataset DOI |
| Second machine | Section 9 | MISSING: results from a second machine |

**Deposit** (for example on Zenodo): the code at the commit used; `results/main`, `results/main-reanalysis` and `results/addendum` with all CSVs and state files; both analysis plans with their tags; `AUDIT.md`; `Paper/`. `scripts/service_calibration.py` and `results/addendum/service_calibration.md`, the source of Table B.2, are **not committed yet**. Check the state files for host names or other private details first. Then add the data set to the references, marked [dataset].

**Second machine.** If it will not be measured, delete the marker; the sentence still stands. It is the objection to expect first.

## Reading still to do

According to `research.md`, these cited works were checked by abstract or search excerpt only. The paper uses them only for what those say. Read them before submission: Akiyama 2017, Weaver 2015, Sasongko 2023, Zaparanuks 2009, Weaver 2013, Röhl 2014, Mytkowicz 2009 and 2010, Burchell 2023, Chen 2010, Xu 2019, Gottschall 2021, Dean 1997, Devsot 2026, Ren 2010 and 2019, Kanev 2015, Bastian 2019, Froyd 2005, Tallent 2009, Tsafrir 2007, Mogul 1991, Moore 2003, Behrens 2022, Petrini 2003, Ferreira 2008, de Oliveira 2023, Craun 2024, Volpert 2025, Georges 2007, Kalibera 2013, Curtsinger 2013, Hoefler 2015, Tullos 2021, Ernst 2023, Zhang 2016, Li 2014, Whitt 1993, Lakens 2017, Field 2007. Record only: Schuirmann 1987, Holm 1979.

## Not made

- **Graphical abstract**: optional, and Elsevier does not allow general-purpose generative AI to make it.
- **Competing interests**: go into Elsevier's declarations tool.
