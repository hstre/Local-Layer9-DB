# Local Layer-9 DB — Architekturentwurf (v0.2, Entwurf zur Abstimmung)

> Status: **Phase 1 und ADR-0001 (Begutachtung) umgesetzt** (siehe README), Phasen 2–6 offen.
> Wo dieses Dokument und [ADR-0001](docs/ADR-0001-review-governance.md) /
> [ADR-0002](docs/ADR-0002-review-corrections.md) / [ADR-0003](docs/ADR-0003-identity-blinding-open-initiative.md)
> abweichen, gelten die ADRs (die jüngste zuletzt). Seit ADR-0003 ist die Identität
> groß-/kleinschreibungs- und symbolerhaltend (`l9-claim-2`).
> Insbesondere ist `claim_id` seit ADR-0002 die Aussage **unter ihren Voraussetzungen**
> (Annahmen, Scope, Definitionen, Bedingungen); `proposition_id` ist der reine Aussageinhalt. v0.2 arbeitet das Working Paper *„Layer 9 — The Missing
> Top Layer of the Internet“* (SSRN 6694758) ein. Offene Punkte sind mit **[OFFEN]** markiert und
> in §12 gesammelt.

## 0. Problem

1. **Chats vergessen.** Claims, Begründungen und Verknüpfungen aus einem Chat fehlen im nächsten.
2. **Copy-Paste verliert Struktur.** Links, Annahmen, Status und Quellen gehen beim Übertragen
   verloren. Übrig bleibt Fließtext.
3. **Literatur kommt zu spät.** Quellenarbeit passiert am Ende statt parallel zur Theorie.

Das Paper benennt genau das: *„Context retention is not claim continuity.“* (§6.3, §16.4).
Diese DB ist ein **lokaler, einzelnutzerfähiger Layer-9-Knoten**. Sie liefert Claim-Kontinuität
über Chats und Modelle hinweg, ohne Kontextfenster teilen zu müssen. Fachlich entspricht das einer
kleinen Kombination aus Phase 1 (Domain-Pilot) und Phase 4 (Multi-LLM-Substrat) des Papers.
Föderation, öffentliche API und Synapse-Matching zwischen Personen sind **nicht** Ziel.

## 1. Quellen und was übernommen wird

| Quelle | Übernommen |
|---|---|
| Layer-9-Paper §12 (ClaimNode) | Schema: `claim_id`, `canonical_form`, `state`, `policy_state`, `half_life`, `branch_parent/lineage`, `provenance[]`, `evidence_edges/conflict_edges`, `spl_version`, `canonicalization_lineage`, `genesis_claim`, `domain_context` |
| Layer-9-Paper §6.1 (Synapse-Rollen) | Operationen: claim, support, challenge, fork, refine, merge, deprecate, annotate, release |
| Layer-9-Paper §10.12 | Evidenzbasierte vs. soziale Stützung werden getrennt gezählt |
| Layer-9-Paper §10.13 | Branch-Begrenzung (D_max), Dispute-Cluster |
| Layer-9-Paper §10.8, §10.18, MIVP 2.1 | Identitätskette Mensch → LLM-Instanz → Operation; Diversitätsregel fürs Versiegeln |
| Alexandria v2.2 | Kategorien, Modalität, Annahmen-Pflicht, Unsicherheits-Tupel und Regel H.2.4, Relationsontologie (Annex F) inkl. Zulässigkeitsmatrix, Patch-DSL, BranchNode, keine stillen Gewinner (H.1.2) |
| SPL (Repo `Alexandria-Semantic-Projection-Layer`) | `canonicalize_text` / `hash_claim` als Identitätsfunktion v1 |
| Joni `layer9_v2` | SQLite, getrennte Räume (Methode/Inhalt/Frage), Overlays, hash-verkettetes Journal |
| Doktores / Joni LAYER9.md | LLM-Output ist nur Kandidat. Kein LLM-Pfad bestätigt etwas. |

## 2. Abbildung des Layer-9-Stacks auf die lokale DB

| Paper-Schicht | Lokal umgesetzt als | Umfang |
|---|---|---|
| **SPL** (Semantik) | `identity.py`: deterministische Kanonisierung + SHA256. Optional ein Ähnlichkeits-Check mit Embeddings, der nur *Kandidaten* für Duplikate liefert | Ehrlich reduziert: Das NLP-Backend von SPL ist laut Paper §11 noch nicht integriert. Darum gibt es zunächst nur syntaktische Kanonisierung (`spl_version = "spl-gw-1"`). Semantische Duplikate werden vorgeschlagen und nie automatisch zusammengelegt. |
| **Alexandria** (Identität, Provenienz, Audit) | Journal (JSONL, hash-verkettet) + Patch-Validierung + Relationsmatrix | voll |
| **PES** (Zeit) | `pes.py`: Halbwertszeit pro Claim, Liste fälliger Wiedervorlagen, Widerspruchsverlauf über die Zeit, Canonicalization-Drift | einfach, regelbasiert |
| **EPC** (Policy) | `policy.py`: Wer darf welche Operation, wann ist ein Fork nötig, wann muss ein Mensch entscheiden, Branch-Begrenzung, Diversitätsregel | regelbasiert, als Konfigurationsdatei |
| **Synapse** (Rollen, Abfrage) | Operationen mit Rollen + Abfrage-API (CLI/MCP). Kein Matching zwischen Personen | Teilmenge |
| **MIVP** (querliegend) | `identities` + Identitätskette an jeder Operation | so weit, wie Anbieter es erlauben (§7) |

Leitregel aus Doktores, hier ebenso: **LLM für Sprache, Regeln für Logik.** Status, Policy-Status,
Literaturstatus, Fork-Entscheidungen und Unterstützungszählung sind deterministisch. Ein LLM
formuliert, extrahiert und schlägt vor, mehr nicht.

## 3. Speicherschichten

```
┌──────────────────────────────────────────────────────────────────┐
│  journal/ops.jsonl     APPEND-ONLY, hash-verkettet                │ ← Quelle der Wahrheit
│  eine Operation pro Zeile, kanonisches JSON                       │
└──────────────────────────────────────────────────────────────────┘
                 │ deterministischer, linearer Rebuild (O(n))
                 ▼
┌──────────────────────────────────────────────────────────────────┐
│  layer9.sqlite         materialisierter Zustand + Indizes + FTS5  │ ← Cache, jederzeit neu baubar
└──────────────────────────────────────────────────────────────────┘
                 │
     ┌───────────┼──────────────────┬────────────────────┐
     ▼           ▼                  ▼                    ▼
   CLI       MCP-Server       Kontextpaket          Intake (Vorschläge
  (l9 …)   (Claude Desktop/   (Markdown für         aus Chats zurück)
            Code)              jeden Chat)
```

Jede Operation hasht nur sich selbst plus `prev_hash`. Ein Gesamt-Snapshot-Hash entsteht nur an
Checkpoints. Damit entfällt das O(n²)-Problem, das Jonis JSON-Store lahmgelegt hat.

**Entschieden:** Das Journal liegt in `data/journal/ops.jsonl` in diesem (öffentlichen) Repo.

## 4. Datenmodell

### 4.1 Räume und Knotentypen

| Space | Typ | Wofür |
|---|---|---|
| content | `claim` | ClaimNode (§4.2) |
| content | `assumption` | Wiederverwendbare Annahme (Alexandria-Pflicht). Selbst ein Claim mit `category=MODEL`, aber eigener Typ, damit „alle Claims an Annahme A“ eine Abfrage ist |
| content | `evidence` | Konkrete Belegstelle: Quelle, Seite, Zitat, eigenes Unsicherheits-Tupel |
| content | `source` | Werk (Paper, Buch, Datensatz) oder eigener Chat/Notiz (`kind=chat`, zählt nicht als Literatur) |
| content | `concept` / `entity` | Begriffe mit Definition, Personen, Modelle, Artefakte |
| content | `branch` | BranchNode (Alexandria H.1.3) |
| content | `dispute_cluster` | Paper §10.13 |
| content | `judgment` | Dokumentierte menschliche Entscheidung (Adjudikation, Siegel, Merge) |
| question | `question` | Forschungsfrage, Teilfrage, offenes Problem, nächster Test |
| method | `method` | Beweisidee, Simulationsansatz, Prüfprotokoll, Prompt-Vorlage |

### 4.2 ClaimNode

Basis ist Paper §12, erweitert um die Alexandria-Pflichtfelder:

```
# Identität (Paper §12, §10.10)
claim_id                 sha256:…   = SHA256(canonical_form) unter spl_version
handle                   C-42       kurzes Alias für Menschen und LLMs, stabil (§5.1)
canonical_form           normalisierte Aussage
statement                Originalformulierung (für Menschen)
spl_version              "spl-gw-1" (Identitätsfunktion, versioniert)
canonicalization_lineage [(spl_version, claim_id), …]   alte IDs bleiben gültige Aliase
semantic_fingerprint     optional (Embedding-Referenz), nie die Identität

# Epistemik (Alexandria)
category                 EMPIRICAL | NORMATIVE | MODEL | SPECULATIVE
modality                 hypothesis | suggestion | evidence | established
subject / predicate / object   optional; predicate aus Annex F (MENTIONS … CAUSES)
scope                    {…}
assumptions[]            → assumption-Knoten (leer ⇒ nie validiert)
uncertainty              {sigma, ci, n, type}, Pflicht nur nach Regel H.2.4
domain_context           z. B. mathematical | physical | conceptual …   (Paper §10.14)

# Zustand (ADR-0001 §2: vier getrennte Ebenen)
state                    proposed | active | deprecated | superseded   (Lebenszyklus, Mensch)
epistemic_status         abgeleitet nach Regelwerk rs-N, nie gesetzt (ADR-0001 §5.2)
flags                    Bitmaske der Prüfmerkmale, abgeleitet, je Bit mit Belegen (§5.1)
release_state            none | internal | publication   (administrativ, keine Prüfung)

# Zeit (PES)
half_life                z. B. "∞" (bewiesen), "180d", "undefined" (Vermutung)
review_due               abgeleitet aus half_life + letzter Prüfung

# Struktur
branch_parent, branch_lineage[]
genesis_claim            bool, Gründungsannahmen des Projekts sichtbar machen

# Abgeleitet, nie direkt gesetzt
provenance[]             (actor, role, identity_chain, timestamp), aus dem Journal
support_evidential       Anzahl support-Operationen mit Belegkante   (Paper §10.12)
support_social           Anzahl support-Operationen ohne Beleg
lit_status               none | mentioned | supported | contested | contradicted
```

**Abbildung auf Alexandria-Status** (ADR-0001 §5.3): `validated` → VALIDATED, `contested` →
STABLE_AMBIGUITY, `refuted`/`superseded`/`withdrawn` → DEPRECATED, sonst UNVALIDATED. SEALED
wird nicht vergeben. FORMAL_ERROR wird beim Schreiben abgewiesen statt gespeichert.

### 4.3 Links (geschlossenes Vokabular)

- **Claim↔Claim** (Annex F.3): `CONTRADICTS`, `PARTIALLY_CONTRADICTS`, `REFINES`,
  `GENERALIZES`, `DERIVED_FROM`, `REPLACES`, `EXTENDS`
- **Claim↔Beleg** (F.4): `HAS_EVIDENCE`, `SUPPORTED_BY`, `MENTIONED_IN`, `CONTRADICTED_BY`,
  `REPLICATED_BY`
- **Raumübergreifend:** `ANSWERS`, `MOTIVATES`, `TESTS`, `BLOCKS`, `USES_METHOD`,
  `DEPENDS_ON` (claim→assumption), `ABOUT` (claim→concept/entity)
- **Ontologisch** (F.5): `INSTANCE_OF`, `SUBCLASS_OF`, `PART_OF`, `RELATED_TO`

`evidence_edges` und `conflict_edges` aus Paper §12 sind **Sichten** auf diese Links und keine
eigenen Felder. Jeder Link hat eigene Provenienz und Identitätskette.

Regelprüfungen beim Schreiben: Zulässigkeitsmatrix (H.2.2, z. B. NORMATIVE+CAUSES ⇒ flagged);
`CONTRADICTS` nur bei gleichem Scope und überlappenden Annahmen, sonst `assumption_mismatch`;
`DERIVED_FROM` verlangt Unsicherheitsfortpflanzung, wo Unsicherheit Pflicht ist.

### 4.4 Operationen (einziger Schreibweg)

Die Synapse-Rollen (Paper §6.1) sind die Operationstypen. Jede wird als Alexandria-Patch
journalisiert:

| Operation | Patch | Wirkung |
|---|---|---|
| `claim` | ADD | neuer ClaimNode, `state=proposed` |
| `support` | LINK | Stützung. Mit Beleg ⇒ evidential, ohne ⇒ social |
| `challenge` | LINK + Konflikt | `CONTRADICTS`/`CONTRADICTED_BY`. Bei erfüllter Bedingung ⇒ `contested`, Branch |
| `fork` | BRANCH | neuer Claim mit `branch_parent`, Elternteil bleibt unverändert |
| `refine` | ADD + `REFINES` | präzisere Version, beide bleiben |
| `merge` | MODIFY | Branches zusammenführen, nur Mensch (EPC-Merge-Autorität) |
| `deprecate` | DEPRECATE | mit Begründung und Ersatzverweis, nichts wird gelöscht |
| `annotate` | ANNOTATE | Kommentar ohne strukturelle Wirkung |
| `submit_review`, `raise_objection`, `respond_objection`, `check_extraction` | JUDGE-Eingaben | Gutachten und Einwände; der Status folgt daraus per Regel (ADR-0001) |
| `open_review`, `advance_review` | — | Prüfrunde verwalten (Mensch) |
| `release` | — | administrative Freigabe, nie eine Prüfung (ADR-0001 §2) |
| `record_attempt` | ADD | Lösungsversuch `T-n`, ändert den Status der Hypothese nie |

Felder jeder Operation: `op_id, prev_hash, op_hash, op, target, payload, timestamp,
actor, role, identity_chain[], session_ref, signature?`.

## 5. LLM-Optimierung

### 5.1 Zwei Identitäten pro Claim
- `claim_id` (sha256, inhaltsbasiert): ist die echte Identität und dedupliziert.
- `handle` (`C-42`, `Q-7`, `A-3`, `S-13`, `E-9`, `M-2`): kurz, stabil und für LLMs zuverlässig
  zitierbar. Wird ein Claim umformuliert und entsteht dadurch eine neue `claim_id`, entsteht ein
  neuer Claim mit `REFINES`/`REPLACES`. Handles werden nie neu vergeben.

### 5.2 Kontextpaket (Chat → Chat ohne Verlust)
`l9 pack --question Q-7 --depth 2 --budget 6000` erzeugt einen deterministischen Markdown-Block:
- Kopfzeile: Paket-Hash, Journal-Kopf (`op_hash`), Datum. Später ist nachweisbar, welchen Stand
  ein Chat gesehen hat.
- Fragen, Claims (eine Zeile pro Claim, feste Feldreihenfolge), Kantenliste, offene Konflikte und
  Branches, Literaturlücken, fällige Wiedervorlagen (PES).
- Rückgabe-Anweisung an das LLM (Intake-Format, §5.3) und die geltenden EPC-Regeln in Kurzform
  („Du darfst vorschlagen, nicht bestätigen“).
- Kürzung nach Budget in fester Priorität: offene Konflikte → Claims am Fragepfad → Annahmen →
  Belege → Rest. Weggelassenes wird **namentlich** gelistet.

Zeilenformat, kompakt und eindeutig parsebar:
```
C-42 [MODEL/hypothesis · active/pending · lit:none · ev1/so2 · hl:∞] "…"  ↑A-3 ⟂C-51 ⇐S-13
```

### 5.3 Intake (Chat → DB)
Das LLM liefert am Ende einen oder mehrere Blöcke:
````
```l9
- op: claim
  statement: "…"
  category: MODEL
  modality: hypothesis
  domain_context: mathematical
  assumptions: [A-3, {new: "…"}]
  links: [{rel: REFINES, to: C-42}]
  evidence: [{doi: "10.…", page: 12, quote: "…"}]
- op: challenge
  target: C-51
  reason: "…"
```
````
`l9 intake <datei>` validiert gegen Schema, Relationsmatrix und EPC. Alles landet als
`state=proposed`. Fehlerhaftes wird gemeldet und nie still verworfen. Felder wie
`epistemic_status`, `flags`, `state: active`, `reviewer_kind` oder `human_reviewed` werden
**gestrippt und protokolliert**.
Danach sichtet ein Mensch mit `l9 review` (annehmen, ablehnen, ändern).

Duplikaterkennung beim Intake: gleiche `claim_id` ⇒ wird als `support` (co-assertion) auf den
bestehenden Claim gebucht (Paper §7.2). Ähnliche Formulierung (optional per Embedding) ⇒ der
Vorschlag wird mit „mögliches Duplikat von C-42“ markiert. Die Entscheidung trifft ein Mensch
(entspricht CIP Step 3).

### 5.4 MCP-Server
Lokaler stdio-Server für Claude Desktop / Claude Code:
`search`, `get`, `neighborhood`, `context_pack`, `open_items` (Konflikte, Lücken, Wiedervorlagen,
offene Fragen), `history` (Provenienz eines Claims) zum Lesen; `propose` (nur Intake-Format,
nur `proposed`) sowie Gutachten über das Blindpaket. **Kein** Tool, das einen Status setzt.

## 6. EPC — Regeln (konfigurierbar, `policy.toml`)

- **Rechte:** Jede Identität darf Inhalte vorschlagen und begutachten. Verwaltungsakte
  (`accept`, `reject`, `deprecate`, Prüfrunden, Freigabe, Quellenkorrekturen, Regelwerke,
  externe Bestätigungen) brauchen eine Kette nur aus Menschen.
- **Status:** wird nach ADR-0001 aus Gutachten, Einwänden, Belegen und Lebenszyklus abgeleitet
  (Regelwerk `rs-1`, versioniert). Es gibt keine Operation, die `validated` setzt.
- **Diversität** (Paper §10.18) zählt über Gutachten: ≥ 2 Familien **und** ≥ 2 unabhängige
  Herleitungslinien. Eine gemeinsame Einzelquelle aller Gutachten blockiert (ADR-0001 §4).
- **Fork statt Revision**, wenn sich Kategorie, Scope oder Prädikatstärke ändert.
- **Branch-Begrenzung:** D_max = 7. Darüber `BRANCH_DEPTH_EXCEEDED` mit Adjudikationsanfrage.
  Dispute-Cluster ab mehr als 12 Branches eines Claims.
- **Kein stiller Gewinner** (H.1.2): Unklare Konflikte bleiben `contested` mit offenem BranchNode.

## 7. MIVP-Zuordnung

Tabelle `identities`:
```
identity_id   I-4
kind          human | llm | tool
label         "claude-opus-5-5 @ claude.ai", "hstre"
model_family  openai | anthropic | google | …   (Familie, nicht Instanz; ADR-0001 §4)
mh, ph, rh, cih   hex (MIVP §3), soweit bestimmbar
verification  unverified | declared | soft | strong
pubkey        optional (Ed25519)
```

Jede Operation trägt eine **Identitätskette** (Paper §10.8): `[human:I-1 → llm:I-4]`, wenn du
über ein LLM arbeitest, oder nur `[human:I-1]`, wenn du selbst schreibst.

**Ehrliche Einschränkung:** Claude, GPT & Co. liefern im Chat keine MIVP-Attestation.
- **declared:** CIH nach MIVP §3 aus *deklariertem* Modellnamen (Platzhalter-MH), Hash der
  Projekt-/Systemanweisung (PH) und deklarierten Parametern (RH). Beweist nichts über das
  tatsächlich antwortende Modell. Macht aber Konfigurationswechsel sichtbar und erlaubt die
  Diversitätsregel auf Ebene „deklarierte Modellfamilie“.
- **soft:** Bei lokalen Modellen wird MH echt nach Appendix A berechnet und signiert
  (Implementierung aus `Alexandria-MIVP` wiederverwenden).
- **human:** Optional Ed25519-Signatur deiner Operationen.

Abfragen: Claims nach Identität, Claims, deren Prüfspur nur aus einer Modellfamilie stammt, und
Claims, deren erzeugende Konfiguration sich seitdem geändert hat.

## 8. Literatur von Anfang an

- `source`/`evidence` sind ab Tag 1 gleichrangig und kommen beim Intake mit, nicht am Ende.
- `lit_status` wird regelbasiert abgeleitet: keine Quelle ⇒ `none`; nur `MENTIONED_IN` ⇒
  `mentioned`; `SUPPORTED_BY`/`HAS_EVIDENCE` ⇒ `supported`; Stützung und Widerspruch ⇒
  `contested`; nur Widerspruch ⇒ `contradicted`. Eigene Chats (`kind=chat`) zählen nicht.
- **Evidenz- vs. Popularitäts-Stützung** (Paper §10.12) wird getrennt gezählt. Die Lücke zwischen
  beiden ist selbst ein Signal: „oft bejaht, dünn belegt“.
- **`l9 gaps`**: laufende Literatur-Arbeitsliste, sortiert nach Abhängigkeit. Ein unbelegter Claim,
  an dem viele andere hängen, steht oben.
- Import: BibTeX/DOI sofort, OpenAlex optional (`Alexandria-Protokoll/openalex_ingest.py`).
  `supported` heißt „es gibt eine gelistete Stützung“, nicht „bestätigt“.

## 9. Projekt-Overlay „Klein-Flasche“

Die DB ist projektneutral. Das Klein-Flaschen-Modell ist ein `project_overlay`: Es legt fest,
welche Fragen, Claims, Annahmen und Quellen zum aktiven Arbeitsgraphen gehören. Die
Gründungsannahmen werden als `genesis_claim=true` markiert, damit sie sichtbar und angreifbar
bleiben (Paper §10.11).

**[OFFEN]** Inhalt des Modells, `domain_context` (mathematisch/topologisch, konzeptuell oder
gemischt), Material für den Erstimport.

## 10. Bezug zu bestehenden Systemen

- **Joni:** gleiches Grundschema. Export in Jonis `layer9_v2`-Format ist vorgesehen (Phase 6).
  Die lokale DB schreibt nie in Jonis Layer 9.
- **Doktores / Kevin:** können Kontextpakete lesen und über Intake liefern, mit denselben Regeln
  wie Chats.
- **SPL:** Identitätsfunktion v1 kompatibel zu `spl_gateway.hash_claim`. Später kann das echte
  SPL-NLP-Backend als `spl_version` 2 dazukommen. Die alten IDs bleiben über
  `canonicalization_lineage` gültig.

## 11. Umsetzungsphasen

| Phase | Inhalt |
|---|---|
| 1 | Schema, Journal (JSONL + Hash-Kette), Rebuild nach SQLite, Identität (spl-gw-1), Validierung (Pflichtfelder, Relationsmatrix, H.2.4), EPC-Grundregeln, Tests |
| 2 | CLI: `claim`, `link`, `get`, `search`, `pack`, `intake`, `review`, `gaps`, `due`, `verify` |
| 3 | MCP-Server (lesen + propose) |
| 4 | Literatur: BibTeX/DOI-Import, optional OpenAlex |
| 5 | MIVP: Identitäten, declared/soft CIH, Signaturen, Diversitätsregel scharf |
| 6 | Duplikat-Kandidaten per Embedding, Joni-Export, HTML-Graphansicht |

Nach Phase 1–2 ist die DB im Alltag nutzbar.

## 11a. Umsetzungsnotizen Phase 1 (Abweichungen und Präzisierungen)

> Teilweise überholt durch ADR-0001: `validate`, `seal`, `flag`, `unflag` und `policy_state`
> sind entfallen; `challenge` ohne `against` erzeugt einen Einwand `O-n` statt einer Annotation.

- **Operationen im Code:** `claim, create, link, support, challenge, fork, refine, annotate`
  (Vorschläge) sowie `register_identity, accept, reject, deprecate, unlink, validate, seal, flag,
  unflag, resolve_branch` (nur Mensch). `merge` ist als `resolve_branch outcome=MERGED kept=…`
  umgesetzt: Der andere Claim wird über `REPLACES` superseded.
- **Mensch direkt ⇒ `active`, sonst `proposed`.** Auch Links eines Menschen bleiben `proposed`,
  solange ein Endpunkt noch `proposed` ist. Ein Konflikt-Link wirkt (contested + BranchNode) erst,
  wenn er aktiv ist.
- **Annehmen als Einheit:** `accept` auf einen Claim aktiviert auch seine neu vorgeschlagenen
  Annahmen und `DEPENDS_ON`-Links. Andere vorgeschlagene Links werden nur gemeldet.
- **Einwände ohne Gegenclaim** (`challenge` ohne `against`) werden zu einer offenen Annotation
  `X-n`. Sie blockiert `validate`, bis ein Mensch sie mit `annotate … answers=X-n` schließt.
- **Konflikt entfernt ⇒ `pending`**, nie direkt zurück auf `validated`/`sealed`.
- **Diversitätsregel** zählt derzeit jede LLM-Beteiligung an Provenienz oder Support,
  einschließlich sozialer Stützung. Das ist schwächer als Paper §10.18 („Validierungskette“).
  Verschärfung ist für Phase 5 vorgesehen.
- **Identität `soft`/`strong`** wird abgelehnt, solange keine echte Attestation implementiert
  ist. Es gibt keine vorgetäuschten Prüfstufen.

## 12. Offene Fragen

1. **Klein-Flaschen-Modell:** Worum geht es inhaltlich, und wo liegen die bisherigen Claims?
2. **Arbeitsumgebung:** Claude Desktop/Code (dann MCP) oder claude.ai Browser/Handy (dann
   Kontextpaket + Intake per Copy-Paste) oder beides/andere LLMs?
3. ~~**Statushoheit**~~ entschieden in ADR-0001: Status wird abgeleitet, Verwaltung bleibt beim
   Menschen (Variante A, Authentisierung derzeit `declared`).
