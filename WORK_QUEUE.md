# Arbeitsvorrat (WORK_QUEUE)

Abgeleitete Ansicht, erzeugt mit `python -m layer9db --home data queue`. Nicht von Hand bearbeiten: Quelle ist das Journal. Sie entscheidet nichts. Eine Aufgabe ist Logistik, kein Wissen (ADR-0004 §3).

Journal-Kopf: `9e2096e409b1645330e9069bd2cfff1b04691b06698377c77ab3187a7102e715`

## Überblick

| Aufgabentyp | offen |
|---|---|
| CHECK_CLASSIFICATION | 48 |
| CHECK_REPRODUCTION | 8 |
| EXTRACTION_CHECK | 52 |
| INDEPENDENT_DERIVATION | 4 |
| METHOD_EXAMINATION | 2 |
| OPEN_QUESTION | 4 |
| REVIEW_ROUND | 1 |

## So nimmst du eine Aufgabe

1. Aufgabe ansehen, mit Eingabe und erlaubten Ergebnisoperationen: `python -m layer9db --home data task show <task_key>`.
2. Übernehmen: `python -m layer9db --home data op task_claim '{"task": "<task_key>"}' --actor I-n [--via I-m]`.
3. Arbeiten. Sichtbar ist nur, was in der Spalte „vor eigener Arbeit sichtbar“ steht.
4. Einreichen: `op task_submit` mit `input_hash`, `request_id` und `result` (eine der `result_ops`). Das Ergebnis ist ein gewöhnlicher Vorschlag, nie eine Governance-Operation.

REVIEW_ROUND ist ein Angebot an die Verwaltung: Ein Mensch öffnet die Runde (`open_review`), mit menschlichen Fachleuten oder einer Modelljury. Keine Aufgabe löst einen kostenpflichtigen Modellaufruf aus. Mathematische Prüfwege haben Vorrang; eine ergänzende Begutachtung deckt nur den nicht rechnerisch entscheidbaren Teil.

Ausgeschlossen sind die Autoren des Claims und bei Prüfaufgaben die Autoren der Aufgabe (ADR-0005 §1). Eine Prüfung durch dieselbe Identität ist nie unabhängig.

## Je Claim

### C-1

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:11b40376298ac5d576022b40f1d77e26 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:2c76cd7f07c0540fec73a1fbc7e1f5ce |

### C-2

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:41c5672ba94ff31c1c352f68e335499b |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:20fe334840db0d79c62a7d4e7d536eb1 |

### C-3

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:62bbe653df128b23d2103f63ae77cfd9 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:de090f245e059ff9c255ddaf7abb7429 |

### C-4

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:bebe35884c66d8b4726a4910088ff444 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:08bcd98117be4b157266dc7304d6c5b7 |

### C-5

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:9d82685271ec0ba3f40a510afebef127 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:c15e25f4046a6929aef4abc264feac0c |

### C-6

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:297c69a42b8fffaf7b4eef3e0dc44c6b |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:04afe0e60fe6ac6707380b9eef2576d3 |

### C-7

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:b62858d829b8160c98a06ba14631eba4 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:325543e29476f7e8d3cb4af372fb53d1 |

### C-8

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:eabc075e957df625d9330c84ac9f5bee |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:9bf4567b0fc99f36aa5f38e72495b25c |

### C-9

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:348e4cbd00e7c4e7486d98077b9b30fd |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:cbcc881f59f9b5caa5adaa76ed856228 |

### C-10

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:57dc064a8ae3fe512504b5448e79975e |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:de590fa832986ba84b89b83ff3fb8988 |

### C-11

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:1e15ada09f0596d6391c464398f21093 |
| EXTRACTION_CHECK | 2 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:a4c91554a905b50d032f383f88ceea72 |

### C-12

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:5761303919c650c7237e42cf6e3a0a55 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:9ad643957b5851961cb22462b50ab943 |

### C-13

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:691a59a7dd7810d2c287cb10edd51365 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:0d6e3ca576e6766f2ae3733e81bb2d2b |

### C-14

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:82b956c9b6f41ed9237132b169cb09d2 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:6a5862665dffc48f938a3b57c8e53603 |

### C-15

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:4400365d9b0f259f8f75683e98cae564 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:f3f6c51260b7dc5b414d2ba49c02dd4c |

### C-16

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:a6329e430e1348dbc926d15d83f00bb9 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:26f9aee4576240f8f8212d0ab69c8fe4 |

### C-17

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:b69b9af03dbfec50a9ea83759c13a244 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:d287dc7f9bf4727b0d27f6f4fe242591 |

### C-18

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:49ff949017c62a7d51e9b21b6479602a |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:5903eb5d0153d6ace40964b93d7ef4ff |

### C-19

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:e4981d29ef2d0090f1701b318270d26d |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:18b4c4f34a292b67790ad9d892d31c08 |

### C-20

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:faca2b626a846904902b0ead44e8e216 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:090f3d757231f94445ab5d91e5ebf77d |

### C-21

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:44caf3342ecb0eb7d8f83ac2a75bf9b8 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:f9971b9153045477cabf7f93b958bd64 |

### C-22

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:2d3a9c0f1fa5b24878e71e7539cb8798 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:feef2317c0bc13eecabe95d8f747cd5b |

### C-23

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:136d69d2026babbd318468a9cb607c99 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:5682083ab375cc98cbe9e3fcfacdbe18 |

### C-24

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:aab4b6a55a19a077dd208a2273736487 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:0339f9005da304b2c08b558bc90998b0 |

### C-25

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:ca63ddd8ba0698a8824b58810cc18550 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:8affc0ef0af198332942b2c2925c017d |

### C-26

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:dd74dd0341f9d3cab5fd8a05135f9b62 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:b01f9cc0b9e882c9ac5f72585dfde3f8 |

### C-27

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:f06d820d5b0be0566c2bf2bef3f04530 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:34c9dfed845a8c0f7a652dc7ba61d9c5 |

### C-28

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:b6bc38f7a43215b97265ef26c12757af |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:6ceae9685358ea81409394fd753a0d0f |

### C-29

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:f5ba42dff70a1f0d0e746e2db596780b |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:2f5e6b23842f99a4c98e2f4d7d4b0ff5 |

### C-30

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:a55b21c2801ad6b309564fd162592f11 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:d1c935dc8577f40c5761367887b92246 |

### C-31

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:293f44a680a4c8b1251518c47fe2d0bb |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:a6757601b0a0ede78823bdb13089483a |

### C-32

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:f21b8503e05e426ef585ca584718c0f3 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:0c40c79f6d332a51cfd9492cb147b6b4 |

### C-33

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:318446a1cd2cfd9316b1a126f0417baf |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:a13c41fc641e17b2ed46e59169b41efc |

### C-34

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:c3fa845d9c2a553bb8e2726bafd71f61 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:6da4c8f41acd94200cea62ed6e2b7c98 |

### C-35

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:48c280f61b70d71fce081baa02c9fdca |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:576f1f0992bbc1d041a20150a36e88cd |

### C-36

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:234b8b2c563187cbe7c94e7e28980f2c |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:d2edca8a0d5802299d5d3260f8b67975 |

### C-37

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:312c3d28d8968cdbce9a76b0290aeb9b |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:e20b31dd9d51a923fcc062ac42c2b0c6 |

### C-38

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:b5ba9418eb09065daf6a9c7c44cd60ba |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:c176357397ef6b12571a86e3abaf33aa |

### C-39

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:388f471390ebad4794a162d0c1351d0d |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:41f81dbd7eb276c664bdda6ec84e649b |

### C-40

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:7e81ce7447faa7200cced072877eda8b |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:f2367d813537f68cbf7a17c4c9e7f594 |

### C-41

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:9162abb67617da22bcf97c2c3e7a58e1 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:90a6044ae83307d7fb18b865660a2599 |

### C-42

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:f67e51c2424d9de6c3c459ea5401b30b |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:62f2f2f397d62d0b1e40666ff0a74a1a |

### C-43

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:cd398b360d39707cd837028b4b9b07ba |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:c27e9bbdc7325272e6addddf20818759 |

### C-44

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:7a09b1219c9f021db5851d984a03c86f |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:c33130e0b079f5ba19104f39d1cc03c0 |

### C-45

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:abfdce2ce87f6380c3e8e0911b2230eb |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:80735706370bd60c0bc1535e6c552fbd |

### C-46

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:e09636e6ad1cfcc458588dd159eda019 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:431aeb8dcb9ee73dcb9bdecc84ace41f |

### C-47

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:28a794655cb519e89cde7f0cabc18f44 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:ebd29b2b648ad9eb5594d3bed645dacb |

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

- Prüfwege: – · Klassifikation nicht unabhängig bestätigt

| Aufgabe | Grund | vor eigener Arbeit sichtbar | ausgeschlossen | task_key |
|---|---|---|---|---|
| CHECK_CLASSIFICATION | no classification by an identity other than the claim's authors | everything public; earlier classifications are visible, so write your own before reading them if you want an independent one | I-2 | task:f02cf377f09db8e01e4c2156220c41c4 |
| EXTRACTION_CHECK | 1 extraction(s) not checked by another identity | everything public about the claim | I-2 | task:560c4de3f480770cb995c9331d9aea96 |

## Aufgaben ohne Claim

| Aufgabe | Grund | task_key |
|---|---|---|
| METHOD_EXAMINATION | method linked to claims, fitness not examined by another identity | task:288eba4d3fc861a680def0b75e5e29b1 |
| METHOD_EXAMINATION | method linked to claims, fitness not examined by another identity | task:4470382df31d37f7cb7d6ed0ed3f55f5 |
| OPEN_QUESTION | open question without an accepted answer | task:85cfd921773cad9d78df59cdb5deb4ad |
| OPEN_QUESTION | open question without an accepted answer | task:f4375c14310401042e01977232240366 |
| OPEN_QUESTION | open question without an accepted answer | task:b7df3532e67383b232c0199de7bf28f8 |
| OPEN_QUESTION | open question without an accepted answer | task:09c19569be13549e571079b0a2622177 |
