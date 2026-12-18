# ADR-0014 — Menschliche Verbindung von Identitäten zu einem Prinzipal

Status: **Entwurf zur Gegenprüfung. Nicht umgesetzt**, keine Änderung an Engine und `data/`.
Datum: 2026-12-18.
Anlass: [F-29](findings/f29_duplicate_identity_principal.md). Dasselbe Modell (Dot) wurde
zweimal mit unterschiedlichem Text registriert und dadurch zu zwei Prinzipalen. Auf einer
Kopie konnte es sich so selbst eine Extraktionsprüfung ausstellen.

## 0. Rückblick (Arbeitsregel seit ADR-0008 v4)

- **ADR-0011 E1, Fassung 1** schlug genau diese Operation vor (`same_principal`: „verbindet nur
  und kann nie trennen“). Die Entscheidung des Projektleiters (ADR-0011 §7, Punkt 2) lautete
  „gleiche Fingerabdrücke werden zusammengefasst“. Die Umsetzung hat die menschliche
  Verbindung daraufhin weggelassen (ADR-0011 §7, Tabelle E1: „Keine Operation
  `same_principal`“).
  - Ob das die Entscheidung so meinte oder nur enger las, ist nachträglich nicht sicher.
  - Dieser Entwurf legt die Frage deshalb ausdrücklich neu vor.
- **F-16 / HANDOVER §4:** Das Restrisiko „gleiches Modell mit anderem Fingerabdruck“ ist seit
  Generation 10 dokumentiert, war aber ungelöst. F-29 ist dieses Restrisiko, jetzt eingetreten.
- **MIVP:** Für gehostete Modelle ist `mh` nur ein Platzhalter über den erklärten Namen
  (`mivp.declared_model_hash`), kein Hash über Gewichte. Solange kein Anbieter attestiert,
  kann kein Fingerabdruck Modellgleichheit beweisen oder ausschließen. ADR-0011 sagt dazu
  schon: „Eine erklärte Identität kann die Modellgleichheit nicht beweisen. Die Verbindung
  ist die vorsichtige Richtung.“
- **Muster `prior_exposure` (ADR-0011 E2):** Eine Erklärung darf Unabhängigkeit nur
  entfernen, nie erzeugen. Dasselbe Muster gilt hier.
- **Alexandria-MIVP** (Klon des Default-Branches, gezielte Textsuche):
  - Dort entsteht der Modell-Hash aus der Modelldatei (`model_path`). Gleichheit folgt aus den
    Bytes, nicht aus einem Namen.
  - Eine Operation, die Identitäten zusammenführt, gibt es dort nicht; sie wird bei echten
    Gewichten auch nicht gebraucht.
  - Die Lücke entsteht erst durch den Platzhalter für gehostete Modelle hier.
- **DESi und Joni:** nicht durchsucht. Die GitHub-Codesuche lieferte hier selbst für sicher
  vorhandene Begriffe null Treffer und ist daher kein Beleg.

## 1. Problem

Unabhängigkeit wird je Prinzipal geprüft. Ein Prinzipal ist heute genau die Menge der
Identitäten mit gleichem `cih`. Bei erklärten Identitäten hängt das am freien Text
`declared_model`. Daraus folgt:

- Zwei Formulierungen für dasselbe Modell ergeben zwei Prinzipale.
- Ein Produktname verdeckt, ob zwei Produkte auf demselben Modell laufen, etwa Dot und
  ChatGPT (I-2), beide `openai`.

Die Engine kann das nicht wissen. Ein Mensch weiß es manchmal, und dann muss die Engine
dieses Wissen verwenden können.

## 2. Entscheidung (Vorschlag)

### E1 Verwaltungsoperation `join_principal` (Generation 13)

```
join_principal {identities: [I-a, I-b, …], reason: "…"}
```

- **Nur Menschen.** Die Operation gehört zu `policy.GOVERNANCE_OPS`. Ein Modell kann sie weder
  ausführen noch beantragen.
- **Begründung** ist Pflicht, nicht leer und kein bloßes Urteil. Es gibt keine
  Längenschwelle.
- **Nur verbinden, nie trennen.** Es gibt keine Gegenoperation. Ein Irrtum lässt sich nicht
  rückgängig machen, er kostet nur Unabhängigkeit. Das ist die vorsichtige Richtung.
- Die Operation gilt **transitiv** und verbindet ganze Prinzipale: Wer mit I-7 verbunden ist,
  ist auch mit allem verbunden, was I-7 per `cih` oder per Verbindung gleichgestellt ist.
- Nur `kind` = `llm` oder `tool`. Ein Mensch ist kein Modell. Ob zwei Menschen derselbe sein
  können, ist nicht Gegenstand dieses ADR.
- **Kanonisches Mitglied** ist wie bisher die zuerst registrierte Identität.

### E2 Eine Funktion, kein zweiter Weg

`conflicts.principal`, `principal_members` und `same_principal` bilden die Klassen aus zwei
Quellen: gleiches `cih` **oder** eine `join_principal`-Kante. Alle Aufrufer (28 Stellen in `src/layer9db/`)
nutzen diese Funktionen schon und bleiben unverändert. Es gibt keine zweite Prüfstelle (Lehre aus
F-6/F-8).

### E3 Wirkung auf Vergangenes: abgeleitet, nicht umgeschrieben

- Das Journal bleibt, wie es ist. Bereits angenommene Operationen werden nicht nachträglich
  abgelehnt.
- **Abgeleitete** Unabhängigkeit wird ab der Journalstelle der Verbindung neu bewertet.
  Beispiele:
  - eine Extraktionsprüfung von I-8 an einer Extraktion von I-7;
  - eine Reproduktion;
  - eine Formalisierungsbestätigung.

  Solche Prüfungen zählen danach **nicht mehr als unabhängig**, weil `rules` die
  Unabhängigkeit aus dem Journal ableitet (ADR-0011 E2).
- Ein so verlorenes Validierungsfundament führt zu `needs_rereview`, **nie** zu einer
  Widerlegung. Das entspricht dem Muster von F-15b und ADR-0013.
- Wie bei `adopt_ruleset` bleibt die Bewertung vor der Verbindung in `reevaluations`.

### E4 Hinweis bei der Registrierung (nur Hinweis, keine Ablehnung)

- Bei `register_identity` eines `llm` mit neuem `cih` nennt die Notiz die vorhandenen
  Identitäten derselben Familie, etwa: „openai: I-2, I-7 schon registriert; falls dasselbe
  Modell, `join_principal`“.
- Die Familie bleibt kein Ausschlussgrund (ADR-0011 §7, Punkt 2).
- Der Hinweis ändert keinen Status und keine Aufgabe. Er ist nur Notiz im Ergebnis.

### E5 Was dieser ADR nicht tut

- Er schließt keine Familie pauschal aus.
- Er führt keinen Textabgleich ein (keine Ähnlichkeit von `declared_model`). Ähnliche Namen
  dürfen höchstens einen Hinweis auslösen, nie verbinden (vgl. `similarity_key`).
- Er behauptet keine Attestierung. Eine Verbindung ist eine **menschliche Erklärung**, kein
  Nachweis. Sie wird als solche gespeichert und angezeigt.
- Was der Mensch nicht weiß, bleibt offen. Ob Dot und I-2 dasselbe Modell sind, entscheidet
  dieser ADR nicht.

## 3. Versionierung

- Generation 13. Vor Generation 13 wird `join_principal` abgewiesen, und die Prinzipale werden
  wie bisher nur über `cih` gebildet.
- Historische Journale laufen byte-gleich nach (`tests/test_replay_history.py`,
  `tests/test_cross_generation_replay.py`).
- Dazu kommen neue Gen-12-Fixtures, geschrieben vom unveränderten Engine.
- `data/` hat heute keine Doppelregistrierung. I-3 und I-4 teilen schon einen `cih`. Der
  Übergang dürfte dort nichts ändern; das wäre wie bei ADR-0013 erst auf einer Kopie zu
  prüfen.

## 4. Tests (geplant)

- Wird I-8 mit I-7 verbunden, wird eine Extraktionsprüfung von I-8 an I-7 abgewiesen
  (Reproduktion von F-29 als Regressionstest).
- Eine Prüfung, die vor der Verbindung angenommen wurde, zählt danach nicht mehr als
  unabhängig. Der Claim geht auf `needs_rereview`, wird nie widerlegt.
- Die Verbindung ist transitiv.
- Es gibt keine Trennung: Jeder Versuch, zu trennen oder wieder unabhängig zu machen, wird
  abgewiesen.
- Ein Modell als Akteur wird abgewiesen.
- Eine leere Begründung wird abgewiesen.
- Vor Generation 13 wird die Operation abgewiesen.

## 5. Fragen an die Gegenprüfung

- **Q1:** War `same_principal` in ADR-0011 §7 gemeint und nur zu eng umgesetzt, oder bewusst
  abgelehnt? Im zweiten Fall: Warum, und gilt der Grund noch?
- **Q2:** Soll eine Verbindung rückwirkend auf abgeleitete Unabhängigkeit wirken (E3), oder
  nur ab ihrer Stelle für neue Operationen? Rückwirkend ist strenger. Es kann bestehende
  Validierungen auf `needs_rereview` setzen.
- **Q3:** Reicht der Hinweis bei der Registrierung (E4), oder soll eine zweite Registrierung
  derselben Familie eine ausdrückliche Erklärung des Menschen verlangen („anderes Modell“ /
  „dasselbe“ / „unbekannt“)? Das wäre strenger, aber eine zusätzliche Pflicht.
- **Q4:** Wie mit „unbekannt“ umgehen, etwa bei Dot und I-2? Vorschlag: dokumentieren, nicht
  verbinden. Prüfungen zwischen ihnen stehen damit unter dem Vorbehalt „Unabhängigkeit nur
  erklärt“, wie heute auch.

## 6. Grenze

Ohne Attestierung durch die Anbieter (MIVP mit Modell-Hash über Gewichte) ist das der
bestmögliche Ersatz, nicht mehr. Die Engine kann nur so genau sein wie das Wissen des
Menschen, der verbindet.
