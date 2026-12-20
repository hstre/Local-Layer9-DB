# Herkunft der Altbestände · Vorschlag (20.12.2026, Claude)

**Status:** nur ein Vorschlag (ADR-0016 §6). Die Vorschlagsdateien und `data/` sind nicht
geändert. Gegenprüfung offen; Steffen entscheidet.

[`vorschlag.json`](vorschlag.json) enthält je Vorschlagsdatei und je Kante:
- die Freitextangabe in der Form `l9-link-provenance-1`;
- Hinweise zur Zuordnung;
- das Ergebnis eines Probelaufs auf einer Kopie von `data/`.

Erzeugt mit:

    PYTHONPATH=src python tools/provenance_legacy.py data research/kleinflasche/literatur/*/proposal.json \
        --json research/kleinflasche/literatur/2026-12-20-herkunft-altbestand/vorschlag.json

## Regeln der Übersetzung

- **Partei mit Kennung `(I-n)`:** wird diese Identität.
- **Name ohne Kennung:** wird über eine feste Tabelle zugeordnet.
  - Claude → I-3. I-3, I-4 und I-8 sind ein Prinzipal.
  - ChatGPT → I-2.
  - Dot → I-7.
  - Die Tabelle muss ein Mensch bestätigen.
- **Alles andere:** wird `external`, z. B. „R. R. Isangulov“.
- **Vorbehalte am Ideengeber:** bleiben als `note` stehen und öffnen das Feld nicht. Beispiele:
  „frühere Quelle nicht festgestellt“, „soweit … belegt“, „als Prüfkandidat“. Siehe Frage R3 im
  ADR.
- **Herkunftsangabe:** bleibt wörtlich als `locator` stehen. Ein GitHub-Commit wird zusätzlich
  als `commit` herausgezogen.
- **Gegenprüfer:** immer `open` mit dem Originaltext. Das gilt für „Claude vorgesehen, sofern …“
  und für „Offen; …“. Eine bedingte Absicht ist keine Zuteilung.

## Ergebnis

- 20 Kanten in 9 Dateien. Alle 9 Dateien laufen nach der Übersetzung einzeln auf einer Kopie
  durch; Wechselwirkungen zwischen den Paketen sind dabei nicht geprüft.
- Ideengeber:
  - Dot (I-7): 13 Kanten;
  - ChatGPT (I-2): 5 Kanten;
  - Claude (I-3): 1 Kante, C-41 → C-38;
  - extern (Isangulov): 1 Kante.
- Mit der übersetzten Herkunft wäre Claude (Prinzipal I-3, auch I-4/I-8) als Ideengeber von
  C-41 → C-38 ausgeschlossen. Claim-Autor ist Claude (I-4/I-8) bei 13 Claims, darunter C-62–C-72;
  keine der 20 Kanten berührt sie.
- Alle Claim-Enden der 19 Kanten aus Teil I–IV hat ChatGPT (I-2) angelegt. ChatGPT kann daher
  keine dieser Kanten unabhängig bestätigen; die Engine leitet das aus dem Journal ab.
- Ohne jede Herkunftsangabe, also neu zu erfassen statt zu übersetzen:
  - `research/kleinflasche/c51_split/proposal.json`;
  - `research/layer9/literatur/claude-conjectures/beziehungen/proposal.json` (C-65 → C-64,
    Ideengeber Claude, Commit `bf668a5`).
