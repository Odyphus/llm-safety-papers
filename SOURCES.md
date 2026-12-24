# Data sources and reuse

This is an independent, bilingual bibliography. Its unit of counting is the OpenReview forum ID. A talk and its poster share one record. The catalogue reflects a particular snapshot. Decisions, author lists, titles and deposited versions can change.

## Conference records

| Source | How it is used |
| --- | --- |
| [NeurIPS 2026 program](https://neurips.cc/virtual/2026/papers.html) and [conference data](https://neurips.cc/Downloads/2026) | Titles, author order, abstracts for screening and presentation types. The programme is deduplicated across venues. |
| [ICLR 2027 on OpenReview](https://openreview.net/group?id=ICLR.cc/2027/Conference) | Individual submissions and decisions. Conditional acceptances are labeled separately. Each entry links to its original record. |
| [Public ICLR 2027 archive](https://huggingface.co/datasets/ngocquanofficial/iclr2027-submissions) · [Independent acceptance list](https://github.com/23whguo/iclr-2027-accepted-papers) | Reconciliation of paper IDs, titles, source keywords and decisions. |
| [Paper Copilot](https://github.com/papercopilot/paperlists) | Supplementary venue, track and metadata checks. |
| [arXiv](https://arxiv.org/) and [Cornell's arXiv metadata](https://www.kaggle.com/datasets/Cornell-University/arxiv) | Title, author and abstract comparisons to identify preprints. Links to browser-readable full text point to arXiv or a page offered by the authors. |
| [DataCite](https://commons.datacite.org/) · [Zenodo](https://zenodo.org/) · [Figshare](https://figshare.com/) | Repository records, preprint DOIs, edition dates, subject terms and author credits. |

### How the list was compiled

1. Start from the main, Evaluations & Datasets and Position Paper tracks at NeurIPS 2026 and accepted or conditionally accepted ICLR 2027 papers. The snapshot contains 9,001 and 10,895 records before topic screening. Workshops, journal presentations, education events and reproducibility sessions are outside this scope.
2. Look for language models and language-enabled systems in titles, abstracts and keywords. Cross model terms with risk and intervention terms, including refusal, deceptive behavior, reward hacking, privacy leakage, prompt injection, evaluation awareness and hidden-state interventions. Review ambiguous hits and check omissions in neighboring categories.
3. Assign one primary topic per forum. Distinguish direct safety research from adjacent work on factuality, fairness, provenance and social impact. Group entries by topic and venue, and order the catalogue alphabetically by title.
4. Match preprints by normalized titles, abstract similarity and author overlap when available. Keep changed titles and the authors of each source separate. A preprint DOI identifies the deposited work. Its presence does not establish the DOI of any later proceedings version.

The selection is an editorial judgment. To request a correction, include a conference URL and the affected index ID in a [GitHub issue](https://github.com/Odyphus/llm-safety-papers/issues).

## Record format

The UTF-8 [JSON catalogue](docs/data/library.json) has a `meta` object and an ordered `papers` list. Empty strings or arrays mean the item was unavailable or could not be verified. The first character of each index ID denotes the main NeurIPS track (N), Evaluations & Datasets (D), Position Papers (P), or ICLR (I).

| Fields | Meaning |
| --- | --- |
| `code`, `id` | Index ID, OpenReview forum ID |
| `venue`, `track`, `status` | Conference, track and presentation type or decision |
| `title`, `by`, `keywords` | Conference title, verified conference author list and source keywords |
| `preprint`, `prepo`, `pt`, `pa` | arXiv ID when present, preprint repository, differing title and preprint authors |
| `doi`, `subjects`, `axdate`, `axversion`, `axlast` | Preprint DOI, arXiv subjects, first deposit date, arXiv version and version date |
| `record`, `forum`, `paper`, `html` | Source abstract page, OpenReview discussion, original PDF link and verified web full text |
| `scope`, `topic`, `focus`, `agent`, `multi` | Editorial scope, primary topic, model setting and cross-cutting flags |

The [topic descriptions](src/topics.json) define the scope of each category in Chinese and English. The spreadsheet contains the paper catalogue, topic counts by conference and sources. Its sources tab records the input JSON checksum.

## Attribution and rights

The [MIT license](LICENSE) applies to the original code, illustrations and editorial writing. Papers, author names, original metadata, trademarks and external resources retain their respective rights and terms. Preserve the item-level source links and follow each source's licensing terms, including [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where applicable. Titles and source credits are normalized for display. Classifications, translated labels and topic descriptions are editorial additions. The repository does not redistribute article PDFs or full abstracts.

- [Source Serif 4](docs/assets/source-serif-4-LICENSE.txt) and [Source Sans 3](docs/assets/source-sans-3-LICENSE.txt) are local Latin font subsets from [Fontsource](https://fontsource.org/), under the SIL Open Font License.
- The GitHub symbol is from [Bootstrap Icons](https://icons.getbootstrap.com/icons/github/) under its [MIT license](docs/assets/bootstrap-icons-LICENSE.txt).
