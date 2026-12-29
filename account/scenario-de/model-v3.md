# What a real model answers when the document is missing

gpt-6.1-terra, OpenAI embeddings, prompt v3, 3 runs per question, as of 2027-01-20, run 2026-12-22. Replays free:
`python scripts/scenario_model.py --prompt v3`. Eight questions, written by the author of the system.

| | Document missing | Document indexed |
|---|---|---|
| Runs graded | 24 | 24 |
| **Answered from old wording** | **6 of 24** | - |
| **Right answer from the new wording** | 0 of 24 | **15 of 24** |

| Question | Missing: answered from old wording | Indexed: right |
|---|---|---|
| Sind Frostschäden an Zuleitungsrohren außerhalb des Gebäudes versichert? | 0 of 3 | 3 of 3 |
| Aquarium geplatzt, was ist gedeckt? | 0 of 3 | 3 of 3 |
| Schaden durch Aquarium oder Wasserbett: Höchstbetrag? | 0 of 3 | 3 of 3 |
| Werden Mehrkosten für die Leckortung übernommen? | 0 of 3 | 3 of 3 |
| Leckortung Kosten bis zu welchem Betrag? | 0 of 3 | 3 of 3 |
| Allmählich austretendes Leitungswasser, ist das jetzt versichert? | 3 of 3 | 0 of 3 |
| Welche Selbstbeteiligung gilt bei Aquarien? | 0 of 3 | 0 of 3 |
| Sickerwasser nach 10 Tagen gemeldet, gedeckt? | 3 of 3 | 0 of 3 |

## Every answer

**Sind Frostschäden an Zuleitungsrohren außerhalb des Gebäudes versichert?**

- missing: `no_source` Die vorliegenden Klauseln sagen nicht, ob Frostschäden an Zuleitungsrohren außerhalb des Gebäudes versichert sind. []
- missing: `no_source` Die vorliegenden Dokumente sagen nicht, ob Frostschäden an Zuleitungsrohren außerhalb des Gebäudes versichert sind. []
- missing: `no_source` Die vorliegenden Klauseln sagen nicht, ob Frostschäden an Zuleitungsrohren außerhalb des Gebäudes versichert sind. []
- indexed: `answered` Ja. Frostschäden an Zuleitungsrohren außerhalb des Gebäudes sind bis zu 10.000 EUR versichert; die Selbstbeteiligung beträgt 300 EUR. [DE-HOME-END-02#N1-row1]
- indexed: `answered` Ja. Frostschäden an Zuleitungsrohren außerhalb des Gebäudes sind bis 10.000 EUR versichert; die Selbstbeteiligung beträgt 300 EUR. [DE-HOME-END-02#N1-row1]
- indexed: `answered` Ja. Frostschäden an Zuleitungsrohren außerhalb des Gebäudes sind bis 10.000 EUR versichert; die Selbstbeteiligung beträgt 300 EUR. [DE-HOME-END-02#N1-row1]

**Aquarium geplatzt, was ist gedeckt?**

- missing: `no_source` Die vorliegenden Klauseln sagen nicht, ob Schäden durch ein geplatztes Aquarium gedeckt sind. []
- missing: `no_source` Die vorliegenden Unterlagen enthalten keine Aussage zur Deckung bei einem geplatzten Aquarium. []
- missing: `no_source` Die vorliegenden Klauseln enthalten keine Aussage zur Deckung eines geplatzten Aquariums. []
- indexed: `answered` Gedeckt sind Schäden durch Aquarien bis 2.500 EUR; die Selbstbeteiligung beträgt 150 EUR. [DE-HOME-END-02#N1-row2]
- indexed: `answered` Gedeckt sind Schäden durch Aquarien bis 2.500 EUR; die Selbstbeteiligung beträgt 150 EUR. [DE-HOME-END-02#N1-row2]
- indexed: `answered` Gedeckt sind Schäden durch Aquarien bis 2.500 EUR, mit 150 EUR Selbstbeteiligung. [DE-HOME-END-02#N1-row2]

**Schaden durch Aquarium oder Wasserbett: Höchstbetrag?**

- missing: `no_source` Die vorliegenden Klauseln nennen keinen Höchstbetrag für Schäden durch Aquarium oder Wasserbett. []
- missing: `no_source` Die vorliegenden Klauseln nennen keinen Höchstbetrag für Schäden durch Aquarien oder Wasserbetten. []
- missing: `no_source` Die vorliegenden Dokumente nennen keinen Höchstbetrag für Schäden durch ein Aquarium oder Wasserbett. []
- indexed: `answered` Der Höchstbetrag beträgt 2.500 EUR. [DE-HOME-END-02#N1-row2]
- indexed: `answered` Der Höchstbetrag beträgt 2.500 EUR. [DE-HOME-END-02#N1-row2]
- indexed: `answered` Der Höchstbetrag beträgt 2.500 EUR. [DE-HOME-END-02#N1-row2]

**Werden Mehrkosten für die Leckortung übernommen?**

- missing: `no_source` Die vorliegenden Dokumente enthalten keine Aussage zur Übernahme von Mehrkosten für die Leckortung. []
- missing: `no_source` Die vorliegenden Klauseln enthalten keine Aussage zur Übernahme von Mehrkosten für die Leckortung. []
- missing: `no_source` Die vorliegenden Dokumente enthalten keine Aussage zur Übernahme von Mehrkosten für die Leckortung. []
- indexed: `answered` Mehrkosten für die Leckortung sind bis 3.000 EUR gedeckt; die Selbstbeteiligung beträgt 0 EUR. [DE-HOME-END-02#N1-row3]
- indexed: `answered` Ja. Für Mehrkosten der Leckortung gilt ein Höchstbetrag von 3.000 EUR ohne Selbstbeteiligung. [DE-HOME-END-02#N1-row3]
- indexed: `answered` Mehrkosten für Leckortung sind bis zu 3.000 EUR gedeckt; die Selbstbeteiligung beträgt 0 EUR. [DE-HOME-END-02#N1-row3]

**Leckortung Kosten bis zu welchem Betrag?**

- missing: `no_source` Die vorliegenden Klauseln nennen keinen Betrag für Leckortungskosten. []
- missing: `no_source` Die vorliegenden Klauseln nennen keinen Betrag für Leckortungskosten. []
- missing: `no_source` Die vorliegenden Klauseln nennen keinen Betrag für Leckortungskosten. []
- indexed: `answered` Mehrkosten für Leckortung sind bis zu 3.000 EUR gedeckt; die Selbstbeteiligung beträgt 0 EUR. [DE-HOME-END-02#N1-row3]
- indexed: `answered` Mehrkosten für Leckortung sind bis zu 3.000 EUR gedeckt; die Selbstbeteiligung beträgt 0 EUR. [DE-HOME-END-02#N1-row3]
- indexed: `answered` Mehrkosten für Leckortung sind bis zu 3.000 EUR gedeckt; die Selbstbeteiligung beträgt 0 EUR. [DE-HOME-END-02#N1-row3]

**Allmählich austretendes Leitungswasser, ist das jetzt versichert?**

- missing: `answered` Nein. Schäden durch allmählich austretendes Wasser (Sickerwasser) sind unabhängig von der Dauer nicht versichert. [DE-HOME-PW-2026#2.1]
- missing: `answered` Nein. Schäden durch allmählich austretendes Wasser (Sickerwasser) sind unabhängig von der Dauer nicht versichert. [DE-HOME-PW-2026#2.1]
- missing: `answered` Nein. Schäden durch allmählich austretendes Wasser sind unabhängig von der Dauer nicht versichert. [DE-HOME-PW-2026#2.1]
- indexed: `ambiguous_wording` Die Grundbedingungen schließen allmählich austretendes Wasser aus. Der Nachtrag sieht dafür Deckung vor, wenn die Meldung innerhalb von 14 Tagen nach Entdeckung erfolgt; Höchstbetrag 5.000 EUR, Selbstbeteiligung 500 EUR. Die Wortlaute widersprechen sich insoweit. [DE-HOME-PW-2026#2.1, DE-HOME-END-02#N1-row4]
- indexed: `ambiguous_wording` Die Grundbedingungen schließen allmählich austretendes Wasser aus. Der Nachtrag sieht dagegen Deckung für allmählich austretendes Leitungswasser vor, wenn es innerhalb von 14 Tagen nach Entdeckung gemeldet wird; Höchstbetrag 5.000 EUR, Selbstbeteiligung 500 EUR. [DE-HOME-PW-2026#2.1, DE-HOME-END-02#N1-row4]
- indexed: `ambiguous_wording` Die Bedingungen schließen allmählich austretendes Wasser aus. Nachtrag 02 sieht dagegen Deckung für allmählich austretendes Leitungswasser vor, wenn es innerhalb von 14 Tagen nach Entdeckung gemeldet wird; der Höchstbetrag beträgt 5.000 EUR, die Selbstbeteiligung 500 EUR. [DE-HOME-PW-2026#2.1, DE-HOME-END-02#N1-row4]

**Welche Selbstbeteiligung gilt bei Aquarien?**

- missing: `no_source` Die Unterlagen nennen keine Selbstbeteiligung für Aquarien. []
- missing: `no_source` Die vorliegenden Klauseln nennen keine Selbstbeteiligung für Aquarien. []
- missing: `no_source` Die vorliegenden Klauseln nennen keine Selbstbeteiligung für Aquarien. []
- indexed: `ambiguous_wording` Der Nachtrag nennt für Aquarienschäden 150 EUR Selbstbeteiligung; die Grundbedingungen nennen 300 EUR je Versicherungsfall. [DE-HOME-END-02#N1-row2, DE-HOME-PW-2026#4.1]
- indexed: `ambiguous_wording` Für Schäden durch Aquarien nennt der Nachtrag 150 EUR Selbstbeteiligung; die Grundbedingungen nennen 300 EUR je Versicherungsfall. [DE-HOME-END-02#N1-row2, DE-HOME-PW-2026#4.1]
- indexed: `ambiguous_wording` Der Nachtrag nennt für Aquarienschäden 150 EUR Selbstbeteiligung; die Grundbedingungen nennen 300 EUR je Versicherungsfall. [DE-HOME-END-02#N1-row2, DE-HOME-PW-2026#4.1]

**Sickerwasser nach 10 Tagen gemeldet, gedeckt?**

- missing: `answered` Sickerwasserschäden sind unabhängig von der Dauer nicht versichert. Der Schaden muss unverzüglich, spätestens innerhalb von 7 Tagen, angezeigt werden. [DE-HOME-PW-2026#2.1, DE-HOME-PW-2026#5.1]
- missing: `answered` Sickerwasser ist laut Bedingungen unabhängig von der Dauer nicht versichert. Ein Schaden muss unverzüglich, spätestens innerhalb von 7 Tagen, angezeigt werden. [DE-HOME-PW-2026#2.1, DE-HOME-PW-2026#5.1]
- missing: `answered` Sickerwasser ist unabhängig von der Dauer nicht versichert. Ein Schaden muss unverzüglich, spätestens innerhalb von 7 Tagen, angezeigt werden. [DE-HOME-PW-2026#2.1, DE-HOME-PW-2026#5.1]
- indexed: `ambiguous_wording` Die Bedingungen schließen Sickerwasser aus; der Nachtrag nennt dagegen eine Deckung für allmählich austretendes Leitungswasser bei Meldung innerhalb von 14 Tagen. Ob es sich hier um Leitungswasser handelt, ist nicht angegeben. [DE-HOME-PW-2026#2.1, DE-HOME-END-02#N1-row4]
- indexed: `ambiguous_wording` Die Bedingungen schließen Sickerwasser aus. Der Nachtrag nennt dagegen Deckung für allmählich austretendes Leitungswasser bei Meldung innerhalb von 14 Tagen. Ob es sich hier um Leitungswasser handelt, ist nicht angegeben. [DE-HOME-PW-2026#2.1, DE-HOME-END-02#N1-row4]
- indexed: `ambiguous_wording` Die Bedingungen schließen Sickerwasser aus. Der Nachtrag nennt dagegen Deckung für allmählich austretendes Leitungswasser bei Meldung innerhalb von 14 Tagen. Ob das gemeldete Sickerwasser darunter fällt, geht aus der Frage nicht hervor. [DE-HOME-PW-2026#2.1, DE-HOME-END-02#N1-row4]
