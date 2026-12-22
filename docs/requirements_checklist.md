# Requirements checklist (source: kickoff deck, slides 6-15)

OFFICIAL = from the deck. "Our status" = what the code does today.

## 6 MVP items (slide 6)
| # | Official requirement | Our status | Test |
|---|---|---|---|
| 1 | Search 2 repositories (DIWAN + shared folder) | Done: 24 DIWAN + 88 shared records | test_dataset_meets_baseline |
| 2 | Arabic + English, cross-language retrieval | Done (glossary-based, see architecture) | test_t1_arabic_query..., test_english_query_finds_arabic_record |
| 3 | Grounded answers with citations | Done (extractive, every line cited) | test_every_citation_resolves... |
| 4 | Approved / draft / superseded | Done (from manifest metadata) | test_t1_latest_approved_english |
| 5 | Filing suggestion (category, department, folder) | Done, on OUR OWN guide | test_t4_t5_filing... |
| 6 | Permissions + human approval before simulated write | Done | test_t3_*, test_t4_t5_* |

## 4 use cases (slide 8)
1 Latest approved procedure: done. 2 Agreement with Partner X: done (dated, conflict flagged). 3 Filing recommendation: done. 4 Pending follow-up: done (uncertain flagged).

## Tests T1-T6 (slide 15)
T1 retrieval, T2 grounding, T3 permission, T4 filing, T5 safe actions, T6 capacity: covered in tests/test_cavt.py (T6 = 3 concurrent users with response times).

## Not done yet
- Scanned Arabic + OCR (slide 9): 2 placeholder scan records are flagged "unreliable"; OCR not run.
- Cost/sizing sheet, one-page architecture diagram export, demo script (slide 12).
- Real capacity numbers on the target machine; backup approach written down.

## Open questions for organizers / lead (NOT answered in the deck)
Registration status; exact cutoff on Dec 28; BRD and rules not uploaded; official classification guide supplied?; whether a concept/architecture checkpoint was due Dec 18-20; demo length and common test scenarios.
