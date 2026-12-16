# Local Layer-9 DB — Architekturentwurf (v0.1, Entwurf zur Abstimmung)

> Status: **Entwurf.** Noch kein Code. Offene Punkte sind mit **[OFFEN]** markiert und am Ende
> gesammelt.

## 0. Problem, das gelöst werden soll

1. **Chats vergessen.** Claims, Begründungen und Verknüpfungen aus einem Chat sind im nächsten
   Chat weg oder kommen nur als lose Zusammenfassung an.
2. **Copy-Paste verliert Struktur.** Beim Übertragen von Chat zu Chat gehen Links, Annahmen,
   Status und Quellen verloren. Übrig bleibt Fließtext.
3. **Literatur kommt zu spät.** Quellenarbeit passiert am Ende statt parallel zur Theoriearbeit.
   Dadurch fällt oft erst spät auf, dass ein Claim unbelegt ist oder der Literatur widerspricht.

Das Ziel ist eine **lokale, dauerhafte Layer-9-Datenbank**. Alle Claims des
Klein-Flaschen-Projekts liegen dort mit Links, Annahmen, Quellen und Historie. Jede LLM-Sitzung
kann sie **strukturiert lesen** und **strukturiert Vorschläge zurückschreiben**.

## 1. Leitprinzipien (übernommen, nicht neu erfunden)

| Prinzip | Herkunft | Konsequenz hier |
|---|---|---|
| Die DB beurteilt keine Wahrheit, nur Zulässigkeit und Nachvollziehbarkeit. | Alexandria I.2/I.3 | Es gibt keinen „wahr“-Status, nur Protokoll-Status. |
| Ein Patch ist der einzige zulässige Zustandsübergang. | Alexandria VII.13, H.2.1 | Kein direktes UPDATE. Jede Änderung ist ein Patch (ADD/MODIFY/DEPRECATE/BRANCH) mit Journal-Eintrag. |
| Claim + Lineage + Patch-Historie bilden die Einheit. | Alexandria H.2.1 | Ein Claim wird nie ohne seine Lineage exportiert. |
| LLM-Output ist immer nur ein Kandidat. | Layer9.md (Joni), Doktores | LLMs erzeugen `proposal`-Patches. Status oberhalb von UNVALIDATED vergibt nur ein Mensch. |
| Kein Mitteln von Unsicherheit, Dissens bleibt sichtbar. | Alexandria VII.4, H.1.2 | Widersprüche werden zu Branches und nie still aufgelöst. |
| Drei getrennte Räume: Methode / Inhalt / Frage. | Joni layer9_v2 §3 | Forschungsfragen sind eigene Objekte, keine Notizen am Claim. |
| Relevanz ist ein Overlay und keine Claim-Eigenschaft. | Joni layer9_v2 §4 | Projektsicht (z. B. „klein-flasche“) als Overlay. |
| SQLite, kein Server, kein Neo4j als Autorität. | Joni layer9_v2 §2 | Eine Datei, stdlib, indiziert. |
| Wer hat das erzeugt? Kryptographische Identität statt Selbstauskunft. | MIVP 2.1 | Jeder Patch trägt eine Identitäts-Zuordnung (§6). |

## 2. Speicherschichten

```
┌──────────────────────────────────────────────────────────────────┐
│  journal/patches.jsonl   APPEND-ONLY, hash-verkettet, in Git     │ ← Quelle der Wahrheit
│  (ein Patch pro Zeile, kanonisches JSON)                         │
└──────────────────────────────────────────────────────────────────┘
                 │ deterministischer, linearer Rebuild (O(n))
                 ▼
┌──────────────────────────────────────────────────────────────────┐
│  layer9.sqlite           materialisierter Zustand + Indizes      │ ← Lese-Cache, git-ignored
│  nodes · links · assumptions · sources · branches · identities   │
│  overlays · fts (Volltext)                                       │
└──────────────────────────────────────────────────────────────────┘
                 │
     ┌───────────┼──────────────────┬────────────────────┐
     ▼           ▼                  ▼                    ▼
   CLI       MCP-Server       Kontextpaket-Export   Intake (Vorschläge
 (l9 …)   (Claude Desktop/      (Markdown für        aus Chats zurück
            Claude Code)        jeden Chat)          in die DB)
```

**Warum das Journal in Git und SQLite nur als Cache:** So ist die DB auf jedem Rechner und in
jeder Claude-Code-Cloud-Sitzung verfügbar (`git pull` und Rebuild). Diffs sind lesbar, und man
kann sehen, wer wann was geändert hat. Das O(n²)-Problem aus Joni entsteht hier nicht. Dort
wurde bei *jedem* Event ein Hash über den Gesamtzustand gebildet. Hier hasht jeder Patch nur
sich selbst plus `prev_hash`, und der Gesamt-Snapshot-Hash wird nur beim Checkpoint gebildet.

## 3. Datenmodell

### 3.1 Knotentypen (`nodes.type`, partitioniert nach `space`)

| Space | Typ | Wofür |
|---|---|---|
| content | `claim` | Zentrale Einheit (Alexandria Annex A, Claim v2) |
| content | `evidence` | Konkrete Belegstelle (Quelle, Seite, Zitat, eigenes Unsicherheits-Tupel) |
| content | `source` | Werk: Paper, Buch, Datensatz, auch eigener Chat/Notiz (Annex A „Work“) |
| content | `concept` | Begriff mit Definition (z. B. „nicht-orientierbare Fläche“) |
| content | `entity` | Person, Institution, Modell, Artefakt |
| content | `judgment` | Dokumentierte Entscheidung eines Menschen über Status/Konflikt |
| content | `branch` | BranchNode (Annex H.1.3) bei unaufgelöstem Dissens |
| question | `question` | Forschungsfrage, Teilfrage, offenes Problem, nächster Test |
| method | `method` | Verfahren: Beweisidee, Simulationsansatz, Prüfprotokoll, Prompt-Vorlage |

### 3.2 Claim (Pflichtfelder fett)

```
id               L9-C-000042          (kurzes, stabiles Handle, siehe §4.1)
content_hash     sha256(kanonischer Inhalt), dedupliziert
**statement**    ein Satz, atomar
**category**     EMPIRICAL | NORMATIVE | MODEL | SPECULATIVE        (Alexandria III.3)
**modality**     hypothesis | suggestion | evidence | established
predicate        MENTIONS … CAUSES (Kausalitätsskala F.2), optional bei Freitext-Claims
subject/object   Verweis auf concept/entity/claim, optional
scope            {Geltungsbereich}
**assumptions[]**  Verweise auf Annahmen-Objekte (Protokollpflicht; leer bedeutet UNVALIDATED)
uncertainty      {sigma, ci, n, type}, Pflicht nur nach Regel H.2.4
**status**       UNVALIDATED | VALIDATED | SEALED | FORMAL_ERROR |
                 STABLE_AMBIGUITY | DEPRECATED   (+ PROPOSED für LLM-Vorschläge vor Sichtung)
lit_status       none | mentioned | supported | contested | contradicted   (abgeleitet, §5)
lineage[]        Patch-IDs
origin_identity  Verweis auf identities (MIVP, §6)
```

Annahmen werden als eigene, wiederverwendbare Objekte geführt und nicht als Strings in jedem
Claim kopiert. Dadurch ist die Abfrage „Welche Claims hängen an Annahme A7?“ eine einzige
Abfrage. Wird A7 fallen gelassen, sieht man sofort alle betroffenen Claims (Alexandria V-A.9:
„foundational assumption invalidated → DEPRECATED“).

### 3.3 Links (geschlossenes Vokabular, gerichtet, typisiert)

Übernommen aus Alexandria Annex A.3 und F.3/F.4 sowie Joni v2:

- **Claim↔Claim:** `CONTRADICTS`, `PARTIALLY_CONTRADICTS`, `REFINES`, `GENERALIZES`,
  `DERIVED_FROM`, `REPLACES`, `EXTENDS`
- **Claim↔Beleg:** `HAS_EVIDENCE`, `SUPPORTED_BY`, `MENTIONED_IN`, `CONTRADICTED_BY`,
  `REPLICATED_BY`
- **Raumübergreifend:** `ANSWERS` (claim→question), `TESTS` (method→claim),
  `MOTIVATES` (claim→question), `BLOCKS` (question→question), `USES_METHOD`,
  `GENERATED_BY`, `DEPENDS_ON_ASSUMPTION`
- **Ontologisch:** `INSTANCE_OF`, `SUBCLASS_OF`, `PART_OF`, `RELATED_TO`

Jeder Link trägt einen eigenen Status, eine eigene Lineage und eine eigene Identitäts-Zuordnung.
Auch ein Link ist eine Behauptung.

Die **Relations-Zulässigkeitsmatrix** (H.2.2) wird regelbasiert geprüft. Ein Beispiel:
`NORMATIVE` + `CAUSES` ist ein FORMAL_ERROR. `CONTRADICTS` ist nur bei gleichem Scope zulässig,
sonst `assumption_mismatch`.

### 3.4 Patch (einziger Schreibweg)

```
patch_id, parent_patch_id, prev_hash, patch_hash
operation        ADD | MODIFY | DEPRECATE | BRANCH | LINK | UNLINK | JUDGE
target           Knoten-/Link-ID
payload          kanonisches JSON
timestamp        monoton
actor            human:<name> | llm:<label> | tool:<name>
identity_id      → identities (MIVP)
session_ref      aus welchem Chat / welcher Sitzung (Freitext + Hash des Transkript-Auszugs)
signature        optional (Ed25519, §6)
```

## 4. LLM-Optimierung (Kern des Entwurfs)

### 4.1 Kurze, stabile Handles
`L9-C-000042`, `L9-Q-000007`, `L9-S-000013`, `L9-A-000003` statt UUIDs. Die Handles überstehen
Copy-Paste, ein LLM kann sie zuverlässig zitieren, und ein Mensch kann sie lesen. Intern hängt
zusätzlich der `content_hash` dran. Neu angelegte, inhaltlich identische Claims werden darüber
erkannt.

### 4.2 Kontextpaket (Chat → Chat ohne Verlust)
`l9 pack --question L9-Q-000007 --depth 2 --budget 6000` erzeugt einen **deterministischen
Markdown-Block** mit:

- Kopfzeile: Paket-Hash, Journal-Stand (letzter Patch-Hash), Datum. So ist später nachweisbar,
  welchen Stand ein Chat gesehen hat.
- Die Frage(n), die betroffenen Claims mit Status/Kategorie/Annahmen, Links als kompakte
  Kantenliste (`C-42 --CONTRADICTS--> C-51`), offene Branches und Literaturlücken.
- Eine feste **Rückgabe-Anweisung** an das LLM: Neue Claims, Links und Einwände gibt es im
  Intake-Format (§4.3) zurück.
- Kürzung nach Token-Budget in fester Priorität: offene Konflikte → Claims am Fragepfad →
  Annahmen → Belege → Rest. Was wegfällt, wird namentlich gelistet („nicht enthalten: C-77,
  C-80 …“). Es gibt keine stille Kürzung.

Das Paket ersetzt die handgeschriebene Zusammenfassung beim Chatwechsel.

### 4.3 Intake (Chat → DB)
Das LLM antwortet am Ende mit einem Block wie:

````
```l9-proposal
- op: ADD claim
  statement: "…"
  category: MODEL
  modality: hypothesis
  assumptions: [L9-A-000003, "neu: …"]
  links: [{rel: REFINES, to: L9-C-000042}]
  sources: [{doi: "10.…", page: 12, quote: "…"}]
```
````

`l9 intake datei.md` (oder per MCP) extrahiert diese Blöcke, validiert sie gegen Schema und
Relationsmatrix und legt alles als **PROPOSED** an. Fehlerhaftes wird gemeldet und nicht still
verworfen. Danach sichtet ein Mensch mit `l9 review` (annehmen, ablehnen oder ändern). Erst dort
entsteht UNVALIDATED oder höher. Ein LLM kann keinen Status setzen. Ein `status:`-Feld im
Vorschlag wird gestrippt und protokolliert (wie in Joni).

### 4.4 MCP-Server (direkter Zugriff, wo möglich)
Für Claude Desktop / Claude Code als lokaler stdio-MCP-Server, mit wenigen schmalen Tools:

| Tool | Art |
|---|---|
| `search(query, filters)` | lesen (FTS5 + Filter auf Status/Kategorie/Frage) |
| `get(handle)` | lesen, Claim + Links + Lineage + Belege |
| `neighborhood(handle, depth, relations)` | lesen |
| `context_pack(…)` | lesen, wie §4.2 |
| `open_items()` | lesen: offene Konflikte, unbelegte Claims, offene Fragen |
| `propose(l9-proposal)` | schreiben, **nur** PROPOSED |

Es gibt bewusst kein `confirm`/`validate`-Tool.

### 4.5 Ausgabeformat für LLMs
Alle Lese-Ausgaben sind kompakt und zeilenorientiert, nicht verschachteltes JSON. Beispiel:
`C-42 [MODEL/hypothesis, UNVALIDATED, lit:none] "…" ⟂C-51 ↑A-3 ←S-13`. Jedes Feld steht an
fester Position. Das spart Tokens und ist trotzdem eindeutig parsebar.

## 5. Literatur von Anfang an statt am Schluss

- `source` und `evidence` sind gleichrangige Knoten ab Tag 1. Quellen werden beim Intake
  mitgeliefert, nicht am Ende nachgetragen.
- **`lit_status` pro Claim wird regelbasiert abgeleitet**, nicht vom LLM geschätzt:
  keine Quelle → `none`; nur `MENTIONED_IN` → `mentioned`; `SUPPORTED_BY`/`HAS_EVIDENCE` →
  `supported`; Stützung und Widerspruch zugleich → `contested`; nur `CONTRADICTED_BY` →
  `contradicted`.
- **Literatur-Lücken-Queue:** `l9 gaps` listet Claims mit `category=EMPIRICAL` oder
  `modality ≥ evidence` und `lit_status=none`. Das ist die laufende Arbeitsliste für
  Literaturarbeit neben der Theoriearbeit.
- Import: BibTeX/DOI sofort, OpenAlex optional (Alexandria hat schon `openalex_ingest.py`).
  Wichtig: Eine Quelle macht einen Claim nicht wahr (Doktores-Regel). `supported` heißt „es gibt
  eine gelistete Stützung“ und nicht „bestätigt“.
- Belege aus eigenen Chats sind als `source` mit `kind=chat` zulässig, werden aber getrennt
  gezählt. Ein eigener Chat ist kein Literaturbeleg.

## 6. MIVP-Zuordnung

Tabelle `identities`:

```
identity_id      kurz, z. B. I-0004
kind             human | llm | tool
label            "claude-opus-5-5 @ claude.ai", "gpt-…", "hstre"
mh, ph, rh, cih  MIVP-Hashes (hex), soweit bestimmbar
verification     unverified | declared | soft | strong        (MIVP §7)
ask_pubkey       optional, falls signiert
first_seen, last_seen
```

**Ehrliche Einschränkung:** Kommerzielle Chat-Anbieter liefern heute keine MIVP-Attestation. Für
Claude/GPT in Chats gibt es also keinen echten Model Hash (MH). Machbar ist:

- **declared:** Aus *deklariertem* Modellnamen (als Platzhalter-MH), Hash der verwendeten
  Projekt-/Systemanweisung (PH) und deklarierten Laufzeitparametern (RH) wird nach MIVP §3 ein
  CIH berechnet. Das beweist nicht, welches Modell geantwortet hat. Es macht aber sichtbar und
  abfragbar, unter welcher *deklarierten* Konfiguration ein Claim entstand und wann sie sich
  geändert hat.
- **soft:** Bei lokalen Modellen (eigene Gewichte) wird MH echt nach Appendix A berechnet,
  inklusive Signatur. Die Implementierung aus `Alexandria-MIVP` wird wiederverwendet.
- **human:** Menschliche Patches bekommen optional eine Ed25519-Signatur.

Abfragen dazu: „Alle Claims, die von Identität X stammen“, „Alle Claims, deren erzeugende
Konfiguration seitdem gewechselt hat“, „Claims, die nur von *einer* Identität gestützt werden“
(Alexandria IV.2: kein einzelnes Modell urteilt).

## 7. Projekt-Overlay „Klein-Flasche“

Die DB ist projektneutral. Das Klein-Flaschen-Modell ist ein `project_overlay`: Es legt fest,
welche Fragen, Claims und Quellen zum aktiven Arbeitsgraphen gehören, mit Projektgewicht und
Projektstatus. So können später weitere Projekte in dieselbe DB, ohne dass sich Claims vermischen.

**[OFFEN]** Inhaltliche Struktur des Modells (siehe §10).

## 8. Bezug zu bestehenden Systemen

- **Joni / Layer 9 v2:** Dasselbe Grundschema (objects/links/journal/overlays). Ein Export
  `l9 export --joni` in Jonis `layer9_v2`-Format ist vorgesehen, aber erst Phase 6. Die lokale DB
  schreibt nie in Jonis Layer 9.
- **Doktores / Kevin:** Können später Kontextpakete lesen und Vorschläge über Intake liefern,
  mit denselben Regeln wie Chats.
- **Alexandria-Protokoll:** Status, Kategorien, Relationen, Patch-DSL und Unsicherheitsregel
  werden übernommen. Dual-Builder (Alpha/Beta) ist hier **nicht** Pflicht. Möglich ist aber:
  zwei Chats/Modelle liefern unabhängig Vorschläge zum selben Kontextpaket, und `l9 diff` zeigt
  die typisierten Unterschiede (Annex B).

## 9. Umsetzungsphasen

| Phase | Inhalt | Ergebnis |
|---|---|---|
| 1 | Schema, Patch-Journal (JSONL + Hash-Kette), Rebuild nach SQLite, Validierung (Pflichtfelder, Relationsmatrix, H.2.4), Tests | Kern steht |
| 2 | CLI: `add`, `link`, `get`, `search`, `pack`, `intake`, `review`, `gaps`, `verify` | Im Alltag benutzbar |
| 3 | MCP-Server (lesen + propose) | Direkter Zugriff aus Claude Desktop/Code |
| 4 | Literatur: BibTeX/DOI-Import, optional OpenAlex, Gaps-Queue | Literatur parallel |
| 5 | MIVP: Identitäten, declared/soft CIH, Signaturen | Herkunft prüfbar |
| 6 | `l9 diff` (zwei Modelle), Joni-Export, einfache HTML-Ansicht des Graphen | Ausbau |

Phase 1–2 halte ich für den Teil, der sofort Nutzen bringt. Ab da kann man Chats damit füttern.

## 10. Offene Fragen

1. **Klein-Flaschen-Modell:** In keinem der Repos finde ich dazu Material. Worum geht es
   inhaltlich, und wo liegen die bisherigen Claims (Chats, Dokumente)? Davon hängt ab, welche
   Konzepte, Fragen und Methoden das Projekt-Overlay vorbelegt.
2. **Layer-9-Paper:** Ein eigenständiges Paper finde ich nicht. Vorhanden sind nur Jonis
   Designnotizen (`LAYER9.md`, `layer9_v2_sqlite.md`). Gibt es ein PDF, das hochgeladen werden
   kann?
3. **Wo arbeitest du mit den LLMs?** Claude Desktop/Claude Code (dann trägt MCP), claude.ai
   im Browser/Handy (dann nur Kontextpaket + Intake per Copy-Paste), ChatGPT o. a.?
4. **Wer darf Status vergeben?** Vorschlag: nur du (Mensch). LLMs ausschließlich PROPOSED.
5. **Speicherort:** Journal in diesem Repo (Git, synchronisierbar) — oder soll es strikt lokal
   und nicht auf GitHub liegen (z. B. wegen unveröffentlichter Ideen)?
