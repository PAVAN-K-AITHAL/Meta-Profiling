# Style notes: recent articles in *Performance Evaluation*

How these were read: the containers article almost in full (to its section 5.6); for the other seven the abstract, introduction, conclusions and section list. Several copies are accepted manuscripts or author versions, so pages are those of the copy. Words run from the first page to the references and come from extracted text (about ±5%).

| Article | Year, DOI | Type | Pages (copy) | Words | Fig. / tab. / ref. |
|---|---|---|---|---|---|
| Wiedner et al., Performance evaluation of containers for low-latency packet processing | 2024, 10.1016/j.peva.2024.102442 | Measurement and tail model | 45 (manuscript) | 12,300 | 18 / 7 / 60 |
| Li, Paolieri, Golubchik, Inference latency prediction for CNNs | 2024, 10.1016/j.peva.2024.102429 | Measurement and model | 32 (manuscript) | 14,500 | 24 / 2 / 86 |
| Karimi, Paul, Wang, I/O performance analysis of ML workloads | 2022, 10.1016/j.peva.2022.102318 | Measurement | 18 (journal) | 9,300 | 12 / 12 / 28 |
| Estro et al., knee detection in cache curves | 2024, 10.1016/j.peva.2024.102410 | Method, simulation | 18 (journal) | 12,300 | 10 / 1 / 55 |
| Hosseini et al., full-duplex massive MIMO | 2024, 10.1016/j.peva.2024.102447 | Measurement | 16 (journal) | 7,800 | 13 / 4 / 38 |
| Liang, Wang, Shenoy, Lilou | 2026, 10.1016/j.peva.2025.102539 | System and model | 12 (two columns) | 9,800 | 11 / 7 / 43 |
| Gilman, Walls, NVIDIA concurrency mechanisms | 2021, 10.1016/j.peva.2021.102234 | Measurement | 21 (preprint) | 11,300 | 8 / 2 / 29 |
| Guo et al., POBO | 2023, 10.1016/j.peva.2023.102376 | Model and experiments | 29 (journal, with appendices) | 13,800 | 11 / 2 / 29 |

Gilman and Walls (2021) lies just outside the 2022-2026 window; it is included because it is the closest in kind.

## Structure

| Article | Sections (words, where the extracted headings allow a count) |
|---|---|
| Wiedner | Introduction 590; background and related work 2,400; optimization analysis 700; setup 1,500; evaluation 3,800; tail model 1,300; recommendations 520; limitations 150; reproducibility 60; conclusion 330 |
| Karimi | Introduction 1,200; background 330; methodology 750; analysis 5,400; discussion 580; conclusion 420 |
| Hosseini | Introduction 1,000; related work 560; algorithms 1,900; data 960; evaluation 2,700; conclusion 300 |
| Gilman | Introduction 670; background 910; workloads 1,200; characterization 3,900; discussion 2,400; related work 800; conclusions |
| Liang | Introduction 1,500; background 1,000; design 2,500; implementation 510; evaluation 2,000; related work 480; conclusion |
| Li | Introduction 1,800; background; measurements and models by processor; results; related work near the end; conclusions |

## Conventions seen

- **Opening.** From a broad use of the technology to one concrete gap, within two or three paragraphs.
- **Contributions.** A list of three or four items at the end of the introduction, then a paragraph that outlines the paper.
- **Related work.** By theme, after the introduction or before the conclusion, ending with the difference to the article.
- **Setup.** Hardware, software versions and configuration, often in a table. Wiedner et al. repeat runs and report the worst one.
- **Uncertainty.** Seldom formal; none of the parts read uses equivalence tests or a preregistered plan. Ours explains both instead of assuming them.
- **Limits.** Often inside the discussion; a separate section in Wiedner et al.
- **Voice.** "We", active; present tense for claims, past for what was done. Plain, with few adjectives.
- **Captions.** "Fig. n." and a short title; explanation mostly in the text. The guide asks for more, so ours explain more.
- **Before the references.** CRediT, competing interests, acknowledgements.

## Target for this paper, and result

About 9,000 to 10,000 words, ten figures, eleven tables and appendices, 50 to 60 references. Result: about 8,400 words, 8 figures (four with two panels), 11 tables (4 more in the separate appendix), 34 references, all published papers, after the authors asked for 30 to 35. This is below the range above.

## Other articles of the journal looked up

No article on the overhead of profilers was found in the journal. Found by title or record only, and therefore **not cited**: Bai and Jia 2026 (10.1016/j.peva.2026.102598), Bruneel and Devos 2025 (10.1016/j.peva.2024.102466), Yildiz et al. 2026 (10.1016/j.peva.2026.102551), and older items (10.1016/j.peva.2014.07.020, 10.1016/j.peva.2013.08.003). The first, on low-overhead network monitoring, may be worth citing once someone has read it. Cited: Wiedner et al., Li et al., Karimi et al.
