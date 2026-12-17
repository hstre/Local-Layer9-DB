# Arbeitsvorrat (WORK_QUEUE)

Abgeleitete Ansicht, erzeugt mit `python -m layer9db --home data queue`. Nicht von Hand bearbeiten: Quelle ist das Journal. Sie entscheidet nichts. Eine Aufgabe ist Logistik, kein Wissen (ADR-0004 §3).

Journal-Kopf: `d358a96018d87c7a11a324b4a97b8cf1e34b2b217695aacce37bad18eb4fe662`

## Überblick

| Aufgabentyp | offen |
|---|---|
| CHECK_REPRODUCTION | 8 |
| EXTRACTION_CHECK | 52 |
| FORMALIZATION | 45 |
| INDEPENDENT_DERIVATION | 4 |
| METHOD_DEVELOPMENT | 66 |
| METHOD_EXAMINATION | 2 |
| OPEN_QUESTION | 4 |
| REVIEW_ROUND | 5 |
| SCOPE_CLARIFICATION | 7 |
| SOURCE_CHECK | 3 |

## So nimmst du eine Aufgabe

1. Aufgabe ansehen, mit Eingabe und erlaubten Ergebnisoperationen: `python -m layer9db --home data task show <task_key>`.
2. Übernehmen: `python -m layer9db --home data op task_claim '{"task": "<task_key>"}' --actor I-n [--via I-m]`.
3. Arbeiten. Sichtbar ist nur, was in der Spalte „vor eigener Arbeit sichtbar“ steht.
4. Einreichen: `op task_submit` mit `input_hash`, `request_id` und `result` (eine der `result_ops`). Das Ergebnis ist ein gewöhnlicher Vorschlag, nie eine Governance-Operation.

REVIEW_ROUND ist ein Angebot an die Verwaltung: Ein Mensch öffnet die Runde (`open_review`), mit menschlichen Fachleuten oder einer Modelljury. Keine Aufgabe löst einen kostenpflichtigen Modellaufruf aus. Mathematische Prüfwege haben Vorrang; eine ergänzende Begutachtung deckt nur den nicht rechnerisch entscheidbaren Teil.

Ausgeschlossen sind die Autoren des Claims und bei Prüfaufgaben die Autoren der Aufgabe (ADR-0005 §1). Eine Prüfung durch dieselbe Identität ist nie unabhängig.

## Je Claim

### C-1

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| SCOPE_CLARIFICATION | scope reported unclear by Z-5 | everything public about the claim | – | task:f68870f9610a5f6430d02dc7987c62d2 |
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:a8198913590902dd82a583218bd8c636 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:a96e0159b53780e0ba2f8368b05f39bc |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:2c76cd7f07c0540fec73a1fbc7e1f5ce |

### C-2

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:1fbbe9b17565ddc0aa9ef5ca15f46b63 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:681636a01d1e3f03a39a803f9c0d7fbf |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:20fe334840db0d79c62a7d4e7d536eb1 |

### C-3

- Prüfwege: symbolic_derivation (general), finite_enumeration (bounded)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:24ae25c5f6c487269c93e2131bfa423f |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:2c3aafd790c4cb40f79e2e6615b4b9b3 |
| METHOD_DEVELOPMENT | route finite_enumeration classified, no enumeration method linked with TESTS | everything public about the claim | – | task:354fb47fca71078aacdf332d1379daa9 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:de090f245e059ff9c255ddaf7abb7429 |

### C-4

- Prüfwege: symbolic_derivation (general), numerical_sample (bounded)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| SCOPE_CLARIFICATION | scope reported unclear by Z-8 | everything public about the claim | – | task:5ac1bedc66ffd40871eaeacf80c3e614 |
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:41b1b332852bc50ac9d3c08b17473fff |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:81317c85311e86d6cd1ffd28ac1461a3 |
| METHOD_DEVELOPMENT | route numerical_sample classified, no numerical method linked with TESTS | everything public about the claim | – | task:3aeabca3bd172c0593acd46276fa37b2 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:08bcd98117be4b157266dc7304d6c5b7 |

### C-5

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:166e1ce19396b5a5a1b8554cd09627f3 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:c51234efa445e25afc80b02194068eb6 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:c15e25f4046a6929aef4abc264feac0c |

### C-6

- Prüfwege: formal_proof (general), symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:7ff186592cd58ca407955d70a98d8bab |
| METHOD_DEVELOPMENT | route formal_proof classified, no formal_proof method linked with TESTS | everything public about the claim | – | task:7038728a11e6cda58cc4a783987b534a |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:9237225c4429d6a18d21ae88d2f09ac6 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:04afe0e60fe6ac6707380b9eef2576d3 |

### C-7

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:3704de702bfe8595190045b6b2f02636 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:b3feac37af1b0e8cdf8dc943433452d0 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:325543e29476f7e8d3cb4af372fb53d1 |

### C-8

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:6dd3c6e0ca6136d213b03c29498357fe |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:30b0619854c3e758c57d6bf8297412e5 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:9bf4567b0fc99f36aa5f38e72495b25c |

### C-9

- Prüfwege: symbolic_derivation (general), finite_enumeration (bounded)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| SCOPE_CLARIFICATION | scope reported unclear by Z-13 | everything public about the claim | – | task:4c169be44f46bc4f2e359f502f12331b |
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:ce11643e6bbbd2e68cfca78090070929 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:c7f31364edaf2ab33aa5e65ae10827b1 |
| METHOD_DEVELOPMENT | route finite_enumeration classified, no enumeration method linked with TESTS | everything public about the claim | – | task:5a838ab9dc5e7b337cab40f2ca34aeb5 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:cbcc881f59f9b5caa5adaa76ed856228 |

### C-10

- Prüfwege: expert_review (judgement)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:de590fa832986ba84b89b83ff3fb8988 |
| REVIEW_ROUND | judgement route classified, no deterministic route known | an offer to the administrator, not a task to take: a human opens the round; reviewers then see only the blind packet | I-2 | task:cc097a5fbed6f0f15d36a65cc59b4b7f |

### C-11

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:0a7f757d9b92fe64dd4aa84b79651409 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:6df115b229c80d59f3325f004efdfb9d |
| EXTRACTION_CHECK | 2 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:a4c91554a905b50d032f383f88ceea72 |

### C-12

- Prüfwege: symbolic_derivation (general), finite_enumeration (bounded)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:fc012ac40f47f3b7730a0ec84a88be12 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:f56d4195e5b44beb69767345ba2417d6 |
| METHOD_DEVELOPMENT | route finite_enumeration classified, no enumeration method linked with TESTS | everything public about the claim | – | task:b213e4a90681f470df967678de1b6e95 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:9ad643957b5851961cb22462b50ab943 |

### C-13

- Prüfwege: numerical_reproduction (instance), source_check (provenance)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| SCOPE_CLARIFICATION | scope reported unclear by Z-17 | everything public about the claim | – | task:9d8a1bb5f757b948b4d0c398d9a3dbf0 |
| METHOD_DEVELOPMENT | route numerical_reproduction classified, no numerical method linked with TESTS | everything public about the claim | – | task:c50460b55609d3636e490874ac2667e1 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:0d6e3ca576e6766f2ae3733e81bb2d2b |
| SOURCE_CHECK | source check classified, no independent evidential support or source objection yet | everything public; read the cited source itself, not only the extraction | I-2 | task:87e4a3acbf1d6408582193bb90a1ecb0 |

### C-14

- Prüfwege: symbolic_derivation (general), expert_review (judgement)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:44f1b402f0e8aa2c8bf3c9d9965840b4 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:1dca74009f95fcf323c649df40f4db66 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:6a5862665dffc48f938a3b57c8e53603 |
| REVIEW_ROUND | judgement route classified, supplementary to a deterministic route | an offer to the administrator, not a task to take: a human opens the round; reviewers then see only the blind packet | I-2 | task:2ab512e898bd695075d2bac02743706a |

### C-15

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:7c9839f44cfca31d251d2918818544f7 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:f480796d4b9128e250571717291328e9 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:f3f6c51260b7dc5b414d2ba49c02dd4c |

### C-16

- Prüfwege: symbolic_derivation (general), numerical_reproduction (instance)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:f7cad9418f8804db7785c91aca9321de |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:487c44f5f2106e5d142f5074bf683571 |
| METHOD_DEVELOPMENT | route numerical_reproduction classified, no numerical method linked with TESTS | everything public about the claim | – | task:3859a45d0743cd42638ea7249f4b58ea |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:26f9aee4576240f8f8212d0ab69c8fe4 |

### C-17

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:41dbbc4a00688edceddccabceae45a53 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:4520c234fc777a9835f67eea6e61154a |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:d287dc7f9bf4727b0d27f6f4fe242591 |

### C-18

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:be8945d9055a9edc28e7d1a570515f04 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:e6b3acbc54c7e58219447faa76f445db |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:5903eb5d0153d6ace40964b93d7ef4ff |

### C-19

- Prüfwege: formal_proof (general), symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:1b9f462d7f558415cd930a44ded0b369 |
| METHOD_DEVELOPMENT | route formal_proof classified, no formal_proof method linked with TESTS | everything public about the claim | – | task:4b39cb15f208c3277ee27226404547f5 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:d92ab85c24c679b13877babb8ed8d2b9 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:18b4c4f34a292b67790ad9d892d31c08 |

### C-20

- Prüfwege: symbolic_derivation (general), finite_enumeration (bounded)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:133ad3fe6290d25d6c01f3d89f66ba4e |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:18d48d9b3a2db27d23e4eee5ea1a03b4 |
| METHOD_DEVELOPMENT | route finite_enumeration classified, no enumeration method linked with TESTS | everything public about the claim | – | task:2046662bab7611e1504ad09c12676612 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:090f3d757231f94445ab5d91e5ebf77d |

### C-21

- Prüfwege: symbolic_derivation (general), expert_review (judgement)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:eb583e83e33f3622aacccdd71a40a883 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:fbb0136a36febd56ab95cf938bdbb7a3 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:f9971b9153045477cabf7f93b958bd64 |
| REVIEW_ROUND | judgement route classified, supplementary to a deterministic route | an offer to the administrator, not a task to take: a human opens the round; reviewers then see only the blind packet | I-2 | task:e3c3e979989030c09c4cf856b630bca4 |

### C-22

- Prüfwege: symbolic_derivation (general), finite_enumeration (bounded)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:78225897010c087fb476ee179dc5568d |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:02aa5c3f2577f8b7bdfca064d5901279 |
| METHOD_DEVELOPMENT | route finite_enumeration classified, no enumeration method linked with TESTS | everything public about the claim | – | task:f967d09c3c0f85e4debb8032f6f79918 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:feef2317c0bc13eecabe95d8f747cd5b |

### C-23

- Prüfwege: symbolic_derivation (general), finite_enumeration (bounded)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:49085b5cc2b59a009d4e2be1c4d4c3ef |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:b4dd622d55d3d4f1a20e94b63222e96c |
| METHOD_DEVELOPMENT | route finite_enumeration classified, no enumeration method linked with TESTS | everything public about the claim | – | task:df61ae663097b6c5210583a006ca7d69 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:5682083ab375cc98cbe9e3fcfacdbe18 |

### C-24

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:705c6aef436e1770674626bea0c52238 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:4348dedf4d85892c957cf35292832f43 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:0339f9005da304b2c08b558bc90998b0 |

### C-25

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:bab77a7abaf9d87acf834bbc225f9ba8 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:444dd52e4f38ce0a694ff9e6eee16329 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:8affc0ef0af198332942b2c2925c017d |

### C-26

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:0d84393e68c04ef95b6494ac5c425f39 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:dafa9819f00efd3d10e7d5da9f0882a1 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:b01f9cc0b9e882c9ac5f72585dfde3f8 |

### C-27

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:209920a7e4a45d664a83d4a07e61649d |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:f31599436a7c9e0685fef2fe65140763 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:34c9dfed845a8c0f7a652dc7ba61d9c5 |

### C-28

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:227c863544bf6fa3ce54cec933fba39f |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:fb3659e995c76b976fbf8967c65e1a02 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:6ceae9685358ea81409394fd753a0d0f |

### C-29

- Prüfwege: formal_proof (general), symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:09f1892f7f90efe43c46cea523f2f8a8 |
| METHOD_DEVELOPMENT | route formal_proof classified, no formal_proof method linked with TESTS | everything public about the claim | – | task:8041f7e0c8efe2efbc9d7f293d2eb6fe |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:13a9d9985a4e0e47c52fa9f581f87bd8 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:2f5e6b23842f99a4c98e2f4d7d4b0ff5 |

### C-30

- Prüfwege: symbolic_derivation (general), finite_enumeration (bounded)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:e7ffde64cbbd53e0c2fc7a00e2d288e0 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:877ea061cbf62adbfa7d0a7b6c1be72e |
| METHOD_DEVELOPMENT | route finite_enumeration classified, no enumeration method linked with TESTS | everything public about the claim | – | task:b924a395c9ff2da74af4d49194e107b3 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:d1c935dc8577f40c5761367887b92246 |

### C-31

- Prüfwege: symbolic_derivation (general), finite_enumeration (bounded)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:10ae456cb159d6345249903d17611167 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:fc0d35c59a0d00efd71d2415caa21ed8 |
| METHOD_DEVELOPMENT | route finite_enumeration classified, no enumeration method linked with TESTS | everything public about the claim | – | task:1b3c6e94243fe0aab51b2da5572f6028 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:a6757601b0a0ede78823bdb13089483a |

### C-32

- Prüfwege: symbolic_derivation (general), finite_enumeration (bounded)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:19e79e67676c34778fbcf8bb00493951 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:6f92c665f2492c3d953014f1b723af08 |
| METHOD_DEVELOPMENT | route finite_enumeration classified, no enumeration method linked with TESTS | everything public about the claim | – | task:51cb7f5e06ad34d80af720c53c16026e |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:0c40c79f6d332a51cfd9492cb147b6b4 |

### C-33

- Prüfwege: symbolic_derivation (general), finite_enumeration (bounded)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:a5dffbb56e94d5feac660abe1ba31f1a |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:c1628cf3f414e2da97f2bff505970de0 |
| METHOD_DEVELOPMENT | route finite_enumeration classified, no enumeration method linked with TESTS | everything public about the claim | – | task:b33e628fd7310c6716dc9982554b8df5 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:a13c41fc641e17b2ed46e59169b41efc |

### C-34

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:72caae18f301e028486b40f8155c3891 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:509034f033fe347a96133bc96cf1b2c8 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:6da4c8f41acd94200cea62ed6e2b7c98 |

### C-35

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| SCOPE_CLARIFICATION | scope reported unclear by Z-39 | everything public about the claim | – | task:67a1ec9c65b5840de3a8c4f438b5cea5 |
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:a18674b30ba586efaed7173393609c2f |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:f9c42df59d79365a6a9f1280b67bc50b |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:576f1f0992bbc1d041a20150a36e88cd |

### C-36

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:35026e2af1becfb30b0c33cb6f593ae9 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:6c04143e712c6b561c3d465ce90d7e20 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:d2edca8a0d5802299d5d3260f8b67975 |

### C-37

- Prüfwege: symbolic_derivation (general), analytic_counterexample (bounded)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| SCOPE_CLARIFICATION | scope reported unclear by Z-41 | everything public about the claim | – | task:5463a28b28eae7ea33468df844d05f82 |
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:8c28d207f84eb4d78a278e20a88807de |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:b0db07bd6c4046b0f4474e326aea9924 |
| METHOD_DEVELOPMENT | route analytic_counterexample classified, no symbolic method linked with TESTS | everything public about the claim | – | task:ca36a31191335d8ef1b6c363cc537c21 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:e20b31dd9d51a923fcc062ac42c2b0c6 |

### C-38

- Prüfwege: symbolic_derivation (general), numerical_sample (bounded)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:d5a1fc1969327c1f87190054b16b1861 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:6498e8f335adacbd997ff74ce39cc960 |
| METHOD_DEVELOPMENT | route numerical_sample classified, no numerical method linked with TESTS | everything public about the claim | – | task:5281a3e5291d604952451982dcd975ac |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:c176357397ef6b12571a86e3abaf33aa |

### C-39

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:57d7dcfeea7da0fbf80bf68a7f461542 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:25b0926071d400c5b938e1b533931b7c |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:41f81dbd7eb276c664bdda6ec84e649b |

### C-40

- Prüfwege: symbolic_derivation (general), numerical_sample (bounded)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:41f5e8ee2294105b2f1177be7dde3938 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:03f49e4b617072842413ae88183a1ed3 |
| METHOD_DEVELOPMENT | route numerical_sample classified, no numerical method linked with TESTS | everything public about the claim | – | task:3ccca2f12ce94486f94856cb5d8a31e5 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:f2367d813537f68cbf7a17c4c9e7f594 |

### C-41

- Prüfwege: finite_enumeration (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:0cb7a8267a787085659c8bdbe869496b |
| METHOD_DEVELOPMENT | route finite_enumeration classified, no enumeration method linked with TESTS | everything public about the claim | – | task:525598707e2d0293f7fa9a5b3c31e414 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:90a6044ae83307d7fb18b865660a2599 |

### C-42

- Prüfwege: finite_enumeration (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:4d05a0ea07c4e1320493aa7ecc6cc524 |
| METHOD_DEVELOPMENT | route finite_enumeration classified, no enumeration method linked with TESTS | everything public about the claim | – | task:77792b3068f8e853455300229f9518e1 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:62f2f2f397d62d0b1e40666ff0a74a1a |

### C-43

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:2d36198a9c7bf8cf12500a248d49457c |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:0481c96931f8a2f1b0c6c62835d27e3f |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:c27e9bbdc7325272e6addddf20818759 |

### C-44

- Prüfwege: symbolic_derivation (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:7647eb3c2b10a8d4f1d49a17e90653c3 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:3e162f33a4c4db97a9d2bcf0939b014f |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:c33130e0b079f5ba19104f39d1cc03c0 |

### C-45

- Prüfwege: finite_enumeration (general)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:38bbab980bbcfc21ac2a498216bf8984 |
| METHOD_DEVELOPMENT | route finite_enumeration classified, no enumeration method linked with TESTS | everything public about the claim | – | task:1061f499f1399c3ea48c70787b3b823a |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:80735706370bd60c0bc1535e6c552fbd |

### C-46

- Prüfwege: symbolic_derivation (general), numerical_reproduction (instance)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:c46f23a28628d5a1ee8cbe8b54f82c42 |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:a068862e2b861d3b14ce47e75f89aed5 |
| METHOD_DEVELOPMENT | route numerical_reproduction classified, no numerical method linked with TESTS | everything public about the claim | – | task:ea3816024a6b4b378ac812364c477a96 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:431aeb8dcb9ee73dcb9bdecc84ace41f |

### C-47

- Prüfwege: numerical_reproduction (instance), source_check (provenance)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| METHOD_DEVELOPMENT | route numerical_reproduction classified, no numerical method linked with TESTS | everything public about the claim | – | task:2b8dfa6e36c3fd7ed98086a0ba32305f |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:ebd29b2b648ad9eb5594d3bed645dacb |
| SOURCE_CHECK | source check classified, no independent evidential support or source objection yet | everything public; read the cited source itself, not only the extraction | I-2 | task:ba7657fe4b10c72779bf9bc7aa44665e |

### C-48

- Prüfwege: symbolic_derivation (general)
- Methoden: M-1 (symbolic, unexamined), M-2 (symbolic, unexamined)
- Vorarbeit: U-1 symbolic → holds (general, I-3), U-2 symbolic → holds (general, I-3)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:5ee593b07b12dd35c4fb0ea7c1a01e1f |
| CHECK_REPRODUCTION | U-1 is documented but not reproduced by another identity | the method and the input; the task pack omits the recorded output hash. Blinding is organisational: the journal is public, so do not read the earlier output before your own run | I-2, I-3 | task:e93f08bdf23598d45e8c33ddd96a32d9 |
| CHECK_REPRODUCTION | U-2 is documented but not reproduced by another identity | the method and the input; the task pack omits the recorded output hash. Blinding is organisational: the journal is public, so do not read the earlier output before your own run | I-2, I-3 | task:ffdd1766b43572343114e358d3986fe7 |
| INDEPENDENT_DERIVATION | all holding checks come from one identity | the claim and its assumptions; not the existing check's method or output — another principle is the point | I-2, I-3 | task:2e585cdd7bffb405d57ad8c5f924cd48 |

### C-49

- Prüfwege: symbolic_derivation (general)
- Methoden: M-1 (symbolic, unexamined), M-2 (symbolic, unexamined)
- Vorarbeit: U-3 symbolic → holds (general, I-3), U-4 symbolic → holds (general, I-3)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:89d9d57b63a63dfecaac227dd6b05094 |
| CHECK_REPRODUCTION | U-3 is documented but not reproduced by another identity | the method and the input; the task pack omits the recorded output hash. Blinding is organisational: the journal is public, so do not read the earlier output before your own run | I-2, I-3 | task:2b9fbb17023070f5e4b7c18e41d5b3c8 |
| CHECK_REPRODUCTION | U-4 is documented but not reproduced by another identity | the method and the input; the task pack omits the recorded output hash. Blinding is organisational: the journal is public, so do not read the earlier output before your own run | I-2, I-3 | task:1d5597f2623b8305d5b144c5fe6fce27 |
| INDEPENDENT_DERIVATION | all holding checks come from one identity | the claim and its assumptions; not the existing check's method or output — another principle is the point | I-2, I-3 | task:e24ab388b786f380951c1114332e41c3 |

### C-50

- Prüfwege: symbolic_derivation (general)
- Methoden: M-1 (symbolic, unexamined), M-2 (symbolic, unexamined)
- Vorarbeit: U-5 symbolic → holds (general, I-3), U-6 symbolic → holds (general, I-3)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:7148a74e40e7110a4e21595a20ad4b01 |
| CHECK_REPRODUCTION | U-5 is documented but not reproduced by another identity | the method and the input; the task pack omits the recorded output hash. Blinding is organisational: the journal is public, so do not read the earlier output before your own run | I-2, I-3 | task:243dc2aa81e8f5594570e40020925488 |
| CHECK_REPRODUCTION | U-6 is documented but not reproduced by another identity | the method and the input; the task pack omits the recorded output hash. Blinding is organisational: the journal is public, so do not read the earlier output before your own run | I-2, I-3 | task:432a959f24e8ff8fb8044ab274a6796d |
| INDEPENDENT_DERIVATION | all holding checks come from one identity | the claim and its assumptions; not the existing check's method or output — another principle is the point | I-2, I-3 | task:ee37efb8327d35162d4cdbe50e452b9b |

### C-51

- Prüfwege: symbolic_derivation (general), expert_review (judgement)
- Methoden: M-1 (symbolic, unexamined), M-2 (symbolic, unexamined)
- Vorarbeit: U-7 symbolic → holds (general, I-3), U-8 symbolic → holds (general, I-3)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:109370c4226029b029c1a2bc53725878 |
| CHECK_REPRODUCTION | U-7 is documented but not reproduced by another identity | the method and the input; the task pack omits the recorded output hash. Blinding is organisational: the journal is public, so do not read the earlier output before your own run | I-2, I-3 | task:e12aae3458d9c4bf89784d740c27bf90 |
| CHECK_REPRODUCTION | U-8 is documented but not reproduced by another identity | the method and the input; the task pack omits the recorded output hash. Blinding is organisational: the journal is public, so do not read the earlier output before your own run | I-2, I-3 | task:1a59564b962fd59c10059a6f6b4216d9 |
| INDEPENDENT_DERIVATION | all holding checks come from one identity | the claim and its assumptions; not the existing check's method or output — another principle is the point | I-2, I-3 | task:54f291b54c386573f11dff62bbca5896 |
| REVIEW_ROUND | judgement route classified, supplementary to a deterministic route | an offer to the administrator, not a task to take: a human opens the round; reviewers then see only the blind packet | I-2 | task:03c577b36f6d2dfc93fca9af4b026cad |

### C-52

- Prüfwege: symbolic_derivation (general), source_check (provenance), expert_review (judgement)

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| SCOPE_CLARIFICATION | scope reported unclear by Z-52 | everything public about the claim | – | task:63e1d9db36bbbbbbca35fe37f303b5b9 |
| FORMALIZATION | a formal route is classified but no formal statement exists | everything public about the claim | – | task:5f1b6ec640c97ebb48fcf5560fd8bfaa |
| METHOD_DEVELOPMENT | route symbolic_derivation classified, no symbolic method linked with TESTS | everything public about the claim | – | task:8844dd15092c53438552a57ef26e5ac3 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:560c4de3f480770cb995c9331d9aea96 |
| SOURCE_CHECK | source check classified, no independent evidential support or source objection yet | everything public; read the cited source itself, not only the extraction | I-2 | task:2aa23e3fd2b4b7ba2acf2c4119d30fc2 |
| REVIEW_ROUND | judgement route classified, supplementary to a deterministic route | an offer to the administrator, not a task to take: a human opens the round; reviewers then see only the blind packet | I-2 | task:741041620c24475176b45b3e3b978cb8 |

## Aufgaben ohne Claim

| Aufgabe | Grund | task_key |
|---|---|---|
| METHOD_EXAMINATION | method linked to claims, fitness not examined by another identity | task:288eba4d3fc861a680def0b75e5e29b1 |
| METHOD_EXAMINATION | method linked to claims, fitness not examined by another identity | task:4470382df31d37f7cb7d6ed0ed3f55f5 |
| OPEN_QUESTION | open question without an accepted answer | task:85cfd921773cad9d78df59cdb5deb4ad |
| OPEN_QUESTION | open question without an accepted answer | task:f4375c14310401042e01977232240366 |
| OPEN_QUESTION | open question without an accepted answer | task:b7df3532e67383b232c0199de7bf28f8 |
| OPEN_QUESTION | open question without an accepted answer | task:09c19569be13549e571079b0a2622177 |
