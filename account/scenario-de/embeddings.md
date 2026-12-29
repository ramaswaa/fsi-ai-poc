# Does the table problem exist with OpenAI embeddings?

Retrieval only, openai:text-embedding-3-small:512, top 6, checked 2026-12-22. A German home handler can read 14 entries with the table as one
block and 17 with one entry per row. The number is the position of the right clause; - means not retrieved.

| | Word match, one block | Word match, rows | OpenAI, one block | OpenAI, rows |
|---|---|---|---|---|
| **New cover: retrieved (top 6)** | 4 of 8 | 7 of 8 | 8 of 8 | 8 of 8 |
| **New cover: in first place** | 0 of 8 | 3 of 8 | 6 of 8 | 6 of 8 |
| **Usual questions: retrieved (top 6)** | 6 of 6 | 6 of 6 | 6 of 6 | 6 of 6 |
| **Usual questions: in first place** | 6 of 6 | 6 of 6 | 6 of 6 | 6 of 6 |
| Sind Frostschäden an Zuleitungsrohren außerhalb des Gebäudes versichert? | 3 | 2 | 3 | 3 |
| Aquarium geplatzt, was ist gedeckt? | - | 1 | 1 | 1 |
| Schaden durch Aquarium oder Wasserbett: Höchstbetrag? | - | 1 | 1 | 1 |
| Werden Mehrkosten für die Leckortung übernommen? | - | 1 | 1 | 1 |
| Leckortung Kosten bis zu welchem Betrag? | - | - | 1 | 1 |
| Allmählich austretendes Leitungswasser, ist das jetzt versichert? | 4 | 2 | 2 | 2 |
| Welche Selbstbeteiligung gilt bei Aquarien? | 3 | 3 | 1 | 1 |
| Sickerwasser nach 10 Tagen gemeldet, gedeckt? | 2 | 2 | 1 | 1 |
| Wie hoch ist die Selbstbeteiligung? | 1 | 1 | 1 | 1 |
| Ab welcher Windstärke gilt Sturm? | 1 | 1 | 1 | 1 |
| Innerhalb wie vieler Tage muss der Schaden angezeigt werden? | 1 | 1 | 1 | 1 |
| Sind Ableitungsrohre außerhalb des Gebäudes versichert? | 1 | 1 | 1 | 1 |
| Zählt die Garage zum versicherten Gebäude? | 1 | 1 | 1 | 1 |
| Was ist die excess (Selbstbeteiligung) beim Wohngebäude? | 1 | 1 | 1 | 1 |
