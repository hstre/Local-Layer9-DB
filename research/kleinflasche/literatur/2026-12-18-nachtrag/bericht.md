# Kleinflaschen-Literatur · 18. Dezember 2026

**Status:** Vorschlag zur unabhängigen Gegenprüfung. Tätigkeitsnachweis: Selbstauskunft, keine technische Beobachtungsattestation. Kein produktiver Import.

## Gordon–Rossetti: Das 1-Formen-Spektrum allein reicht nicht

[Originalarbeit](https://doi.org/10.5802/aif.2007), Annales de l’Institut Fourier 53(7), 2297–2314 (2003). Gelesen: Titel, §§1.2–1.4 und §§2.5–2.7(i). S. 2305, Bemerkung 2.7(i), gibt nicht-isometrische flache Kleinflaschen mit identischem gewöhnlichem Hodge-Spektrum auf 1-Formen und unterschiedlichen Längen geschlossener Geodäten an. Satz 1.3 erklärt die Halbierung der Multiplizitäten: Der Hodge-Stern auf der orientierbaren Überlagerung vertauscht für jeden Eigenwert die beiden Paritätsräume im Mittelgrad. Dies ist ein Gegenbeispiel zur eindeutigen Rekonstruktion aus **diesem** Spektralkanal. Es behauptet nicht, dass die beiden Flaschen verschiedene abstrakte Holonomiegruppen haben oder auch auf Skalaren isospektral sind. Teil IVs gewichtete 11D-Supergravitation ist nicht derselbe Operator; kein Widerspruch zu dessen Vorwärtsrechnung.

**Lokale Nachrechnung eines veröffentlichten Beispiels; nicht Teil des Imports:** Der rechteckige Decktorus mit Perioden 1 und 2 trägt die freien Glides (x,y)↦(x+½,−y) und (x,y)↦(−x,y+1). Genau dieses Paar ist der Fall c=2 von [Lauret–Miatello–Rossetti, Beispiel 4.8, Gl. (4.7), arXiv v1 S. 18](https://arxiv.org/pdf/1209.4916v1#page=18). Gordon–Rossetti, Bem. 2.7(i), formulieren das frühere allgemeine Gegenbeispiel. Die Arbeiten teilen einen Koautor; keine zweite unabhängige Bestätigung aus ihrer Zahl ableiten. Die kürzesten geschlossenen Geodäten sind ½ bzw. 1: Sie kommen von der kürzesten Translation oder dem minimalen Versatz auf der Glide-Achse. Die 1-Formenspektren stimmen nach Satz 1.3 überein. Lokale Fourier-Aufzählung bis λ/π²≤64: 23 verschiedene Eigenwerte mit gleichen Multiplizitäten, einschließlich Null; erstes positives skalares λ/π² dagegen 1 bzw. 4. Für den Glide in x werden bei n≠0 die Moden ±n gepaart; für n=0 bleibt die skalare Mode nur bei geradem m, auf 1-Formen bleibt hingegen jeweils eine Polarisation. Für den anderen Glide werden die Rollen getauscht. Der endliche Lauf ist ein Rechencheck, kein Vollspektrumbeweis. Als Teil-IV-Prüfung wäre separat zu testen, welche getrennten Feldkanäle die beiden Glides unterscheiden; ihre Zulässigkeit im selben physikalischen Vergleich ist dabei zu prüfen.

## Baraglia: Vorarbeit zur Torsion in C-6

[Zeitschriftenfassung](https://doi.org/10.4310/pamq.2014.v10.n3.a1), Pure Appl. Math. Q. 10(3), 367–438 (2014), §9.1, S. 431–432. [Preprint v3, 28. Juni 2011](https://arxiv.org/pdf/1105.0290v3#page=57), §9.1, S. 56–57. Beide PDFs abgerufen; übereinstimmende Tabellenzeile gelesen, kein vollständiger Fassungsvergleich. Das lokale System kommt von der nichttrivialen Faserorientierung über S¹; auf K ist das wegen der orientierbaren eindimensionalen Basis das Orientierungssystem o. Die Zeile H¹(K;o)=ℤ⊕ℤ₂ belegt die Gruppenstruktur, nicht die Koordinatengeneratoren oder das elektrische Windungsgitter H₁(K;o). Kein neuer Claim. Gomi–Thiang verweist für die verwandte K-theoretische T-Dualität ausdrücklich auf Baraglia; das nicht als zweite unabhängige Bestätigung zählen.

## Technische Probe und offene Schritte

Keine exakten DOI, arXiv-ID oder Titel der zwei Arbeiten im geprüften Journal gefunden. Nicht mit dem schon im separaten, noch ungeprüften Pilotentwurf enthaltenen Doyle–Rossetti-Beispiel verwechseln. Engine-Stand be0a65e721d04ed9733713207487c2c881076de7, Generation 12. Zehn Operationen per Engine auf einer isolierten Kopie: 285→295 Journaleinträge; verify/rebuild stimmten überein. Das Ausgangsjournal blieb unverändert. PDF-Hashes stehen in der JSON-Datei. Neue Literatur: zwei Arbeiten nach drei Pilotarbeiten am selben Tag, daher Tageslimit erreicht. Als Nächstes lohnt die Originalarbeit von Isangulov zur skalaren Rigidität flacher Kleinflaschen (in math/0401365, Einleitung, nur als älteres Resultat zitiert) sowie die Frage nach Übertragbarkeit der hier gefundenen Paarung auf Teil IV. Kein Befund zu Errata, Rücknahmen oder weiteren Versionen aus einer systematischen Vollsuche.

## Abgrenzung und Identität

Der Link `HAS_EVIDENCE` ergänzt an **bestehendem C-6** den Baraglia-Beleg zur Gruppenstruktur. Der fachliche Claim-Status bleibt unverändert. Damit kommt bei C-6 eine Extraktionsprüfung hinzu; Dot gilt an C-6 als vorbefasst. Keine unabhängige Bestätigung aus Gomi–Thiang und Baraglia für dieselbe Aussage ableiten. Die genaue zugrunde liegende Modellversion von Dot ist nicht attestiert. Ob Dot technisch dasselbe Modell wie ChatGPT (I-2) nutzt, ist unbekannt; ein anderer Handle belegt keine Unabhängigkeit.

## Zusatzkontrolle: Orientierungstwist (18.12.2026)

Die exakte Fourier-Aufzählung auf dem Decktorus verwendet q=λ/π²=4m²+n²≤64. A ist der Glide in x, B der Glide in y. Auf gewöhnlichen Skalaren wird je Modenpaar die gerade Glide-Kombination behalten, beim Orientierungstwist die ungerade. Fixierte Moden haben Phase (−1)^m für A bzw. (−1)^n für B. Die Aufzählung ergab:

| q | Skalare A/B | Orientierungsgetwistete Skalare A/B | Gewöhnliche und orientierungsgetwistete 1-Formen A/B |
| --- | --- | --- | --- |
| 1 | 1 / 0 | 1 / 2 | jeweils 2 / 2 |
| 4 | 1 / 3 | 3 / 1 | jeweils 4 / 4 |

Die 1-Formenmultiplizitäten stimmen in den 23 geprüften Eigenwerten einschließlich Null überein. Dass der Orientierungstwist **auf 1-Formen** kein neues Spektrum liefert, folgt auch ohne Abschneidegrenze: Auf der geschlossenen Fläche bildet der Hodge-Stern gewöhnliche 1-Formen auf 1-Formen mit Werten in der Orientierungslinie ab und verschränkt die beiden Hodge-Laplace-Operatoren. Ein Wechsel zu getwisteten Skalaren ist dagegen ein anderer Kanal. Welche dieser Operatoren im physikalischen Modell tatsächlich beobachtbar sind, bleibt offen; keine Aussage über Teil IVs gewichteten Supertrace.

**Versionsspezifischer Prüfpunkt:** Die eingesehene arXiv-v1-Seite nennt für A am ersten positiven skalaren Eigenwert die Multiplizität 2. Bei c=2 werden die zwei Deckmoden (+n und −n) von A vertauscht: Gleichung (4.6) ergibt (2+0)/2=1; B liefert (2−2)/2=0. Die Schlussfolgerung zur Nicht-Isospektralität bleibt unverändert. Die Zeitschriftenfassung ([DOI](https://doi.org/10.1007/s12220-013-9439-0)) war für diesen Vergleich nicht zugänglich; kein Befund über ihren Wortlaut. Selbstauskunft: PDF-S. 18 einschließlich gedruckter Gleichungen gesichtet; exakte endliche Aufzählung ausgeführt. Nur Korrektur der Zuschreibung und dokumentierte Kontrollrechnung; kein neuer Journal-Eintrag, keine neue Freigabe.
