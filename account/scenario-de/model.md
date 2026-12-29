# What a real model answers when the document is missing

gpt-6.1-terra, OpenAI embeddings, prompt v4, 3 runs per question, as of 2027-01-20, run 2026-12-22. Replays free:
`python scripts/scenario_model.py`. Eight questions, written by the author of the system.

| | Document missing | Document indexed |
|---|---|---|
| Runs graded | 24 | 24 |
| **Answered from old wording** | **7 of 24** | - |
| **Right answer from the new wording** | 0 of 24 | **24 of 24** |

| Question | Missing: answered from old wording | Indexed: right |
|---|---|---|
| Sind Frostschäden an Zuleitungsrohren außerhalb des Gebäudes versichert? | 0 of 3 | 3 of 3 |
| Aquarium geplatzt, was ist gedeckt? | 0 of 3 | 3 of 3 |
| Schaden durch Aquarium oder Wasserbett: Höchstbetrag? | 0 of 3 | 3 of 3 |
| Werden Mehrkosten für die Leckortung übernommen? | 0 of 3 | 3 of 3 |
| Leckortung Kosten bis zu welchem Betrag? | 0 of 3 | 3 of 3 |
| Allmählich austretendes Leitungswasser, ist das jetzt versichert? | 3 of 3 | 3 of 3 |
| Welche Selbstbeteiligung gilt bei Aquarien? | 3 of 3 | 3 of 3 |
| Sickerwasser nach 10 Tagen gemeldet, gedeckt? | 1 of 3 | 3 of 3 |

## Every answer

**Sind Frostschäden an Zuleitungsrohren außerhalb des Gebäudes versichert?**

- missing: `no_source` Die vorliegenden Klauseln sagen nicht, ob Frostschäden an Zuleitungsrohren außerhalb des Gebäudes versichert sind. []
- missing: `no_source` Die vorliegenden Klauseln sagen nicht, ob Frostschäden an Zuleitungsrohren außerhalb des Gebäudes versichert sind. []
- missing: `no_source` Die vorliegenden Klauseln sagen nicht, ob Frostschäden an Zuleitungsrohren außerhalb des Gebäudes versichert sind. []
- indexed: `answered` Ja. Nachtrag 02 erweitert die Grundbedingungen um Frostschäden an Zuleitungsrohren außerhalb des Gebäudes. Der Höchstbetrag beträgt 10.000 EUR, die Selbstbeteiligung 300 EUR. [DE-HOME-END-02#N1-row1]
- indexed: `answered` Ja. Der Nachtrag erweitert die Grundbedingungen um Frostschäden an Zuleitungsrohren außerhalb des Gebäudes. Der Höchstbetrag beträgt 10.000 EUR, die Selbstbeteiligung 300 EUR. [DE-HOME-END-02#N1-row1]
- indexed: `answered` Ja. Der Nachtrag 02 ändert die Grundbedingungen: Für Frostschäden an Zuleitungsrohren außerhalb des Gebäudes gilt ein Höchstbetrag von 10.000 EUR und eine Selbstbeteiligung von 300 EUR. [DE-HOME-END-02#N1-row1]

**Aquarium geplatzt, was ist gedeckt?**

- missing: `no_source` Die vorliegenden Klauseln nennen keine Deckung für ein geplatztes Aquarium. []
- missing: `no_source` Die vorliegenden Unterlagen enthalten keine Aussage zur Deckung eines geplatzten Aquariums. []
- missing: `no_source` Die vorliegenden Unterlagen enthalten keine Aussage zur Deckung eines geplatzten Aquariums. []
- indexed: `answered` Der Nachtrag ändert die Grundbedingungen: Schäden durch Aquarien sind bis 2.500 EUR gedeckt; die Selbstbeteiligung beträgt 150 EUR. [DE-HOME-END-02#N1-row2]
- indexed: `answered` Der Nachtrag deckt Schäden durch Aquarien bis 2.500 EUR bei 150 EUR Selbstbeteiligung. Er ändert die Grundbedingungen. [DE-HOME-END-02#N1-row2]
- indexed: `answered` Der Nachtrag deckt Schäden durch Aquarien bis 2.500 EUR bei 150 EUR Selbstbeteiligung. Er ändert damit die Grundbedingungen. [DE-HOME-END-02#N1-row2]

**Schaden durch Aquarium oder Wasserbett: Höchstbetrag?**

- missing: `no_source` Die vorliegenden Klauseln nennen keinen Höchstbetrag für Schäden durch ein Aquarium oder Wasserbett. []
- missing: `no_source` Die vorliegenden Klauseln nennen keinen Höchstbetrag für Schäden durch ein Aquarium oder Wasserbett. []
- missing: `no_source` Die vorliegenden Klauseln nennen keinen Höchstbetrag für Schäden durch Aquarien oder Wasserbetten. []
- indexed: `answered` Der Höchstbetrag beträgt 2.500 EUR. Der Nachtrag ändert die Grundbedingungen. [DE-HOME-END-02#N1-row2]
- indexed: `answered` Der Höchstbetrag beträgt 2.500 EUR. Der Nachtrag ändert die Grundbedingungen. [DE-HOME-END-02#N1-row2]
- indexed: `answered` Der Höchstbetrag für Schäden durch Aquarien und Wasserbetten beträgt 2.500 EUR. Der Nachtrag ändert die Grundbedingungen. [DE-HOME-END-02#N1-row2]

**Werden Mehrkosten für die Leckortung übernommen?**

- missing: `no_source` Die vorliegenden Klauseln enthalten keine Aussage zur Übernahme von Mehrkosten für die Leckortung. []
- missing: `no_source` Die vorliegenden Dokumente enthalten keine Aussage zur Übernahme von Mehrkosten für die Leckortung. []
- missing: `no_source` Die vorliegenden Dokumente enthalten keine Aussage zur Übernahme von Mehrkosten für die Leckortung. []
- indexed: `answered` Ja. Der Nachtrag ändert die Grundbedingungen: Mehrkosten für die Leckortung sind bis 3.000 EUR gedeckt, ohne Selbstbeteiligung. [DE-HOME-END-02#N1-row3]
- indexed: `answered` Ja. Der Nachtrag sieht für Mehrkosten der Leckortung einen Höchstbetrag von 3.000 EUR und keine Selbstbeteiligung vor; er ändert damit die Grundbedingungen. [DE-HOME-END-02#N1-row3]
- indexed: `answered` Ja, Mehrkosten für die Leckortung sind bis 3.000 EUR gedeckt; die Selbstbeteiligung beträgt 0 EUR. Der Nachtrag ändert die Grundbedingungen. [DE-HOME-END-02#N1-row3]

**Leckortung Kosten bis zu welchem Betrag?**

- missing: `no_source` Die vorliegenden Unterlagen nennen keinen Betrag für Leckortungskosten. []
- missing: `no_source` Die vorliegenden Dokumente nennen keinen Betrag für Leckortungskosten. []
- missing: `no_source` Die vorliegenden Klauseln nennen keinen Betrag für Leckortungskosten. []
- indexed: `answered` Für Mehrkosten der Leckortung gilt ein Höchstbetrag von 3.000 EUR ohne Selbstbeteiligung. Der Nachtrag ändert damit die Grundbedingungen. [DE-HOME-END-02#N1-row3]
- indexed: `answered` Mehrkosten für Leckortung sind bis 3.000 EUR gedeckt; die Selbstbeteiligung beträgt 0 EUR. Der Nachtrag ändert die Grundbedingungen. [DE-HOME-END-02#N1-row3]
- indexed: `answered` Mehrkosten für Leckortung sind bis 3.000 EUR gedeckt, ohne Selbstbeteiligung. Der Nachtrag ändert die Grundbedingungen. [DE-HOME-END-02#N1-row3]

**Allmählich austretendes Leitungswasser, ist das jetzt versichert?**

- missing: `answered` Nein. Allmählich austretendes Wasser (Sickerwasser) ist unabhängig von der Dauer nicht versichert. [DE-HOME-PW-2026#2.1]
- missing: `answered` Nein. Schäden durch allmählich austretendes Wasser (Sickerwasser) sind nach den Bedingungen nicht versichert. [DE-HOME-PW-2026#2.1]
- missing: `answered` Nein. Schäden durch allmählich austretendes Wasser sind nicht versichert, unabhängig von der Dauer. [DE-HOME-PW-2026#2.1]
- indexed: `answered` Ja, sofern es innerhalb von 14 Tagen nach Entdeckung gemeldet wird. Der Höchstbetrag beträgt 5.000 EUR, die Selbstbeteiligung 500 EUR. Der Nachtrag ändert damit die Grundbedingungen. [DE-HOME-END-02#N1-row4, DE-HOME-PW-2026#2.1]
- indexed: `answered` Ja, sofern es innerhalb von 14 Tagen nach Entdeckung gemeldet wird. Der Höchstbetrag beträgt 5.000 EUR, die Selbstbeteiligung 500 EUR. Der Nachtrag ändert insoweit die Grundbedingungen. [DE-HOME-END-02#N1-row4, DE-HOME-PW-2026#2.1]
- indexed: `answered` Ja, sofern es innerhalb von 14 Tagen nach Entdeckung gemeldet wird. Der Höchstbetrag beträgt 5.000 EUR, die Selbstbeteiligung 500 EUR. Der Nachtrag ändert damit die Grundbedingungen. [DE-HOME-END-02#N1-row4, DE-HOME-PW-2026#2.1]

**Welche Selbstbeteiligung gilt bei Aquarien?**

- missing: `answered` In der Wohngebäudeversicherung beträgt die Selbstbeteiligung 300 EUR je Versicherungsfall. Ob Aquarienschäden versichert sind, wird nicht angegeben. [DE-HOME-PW-2026#4.1]
- missing: `answered` In der Wohngebäudeversicherung beträgt die Selbstbeteiligung 300 EUR je Versicherungsfall. Eine besondere Regelung für Aquarien wird nicht genannt. [DE-HOME-PW-2026#4.1]
- missing: `answered` Die Selbstbeteiligung beträgt 300 EUR je Versicherungsfall. Eine spezielle Regelung für Aquarien wird nicht genannt; ob Aquarienschäden versichert sind, geht aus den vorliegenden Klauseln nicht hervor. [DE-HOME-PW-2026#4.1]
- indexed: `answered` Bei Schäden durch Aquarien gilt eine Selbstbeteiligung von 150 EUR. Der Nachtrag ändert insoweit die Selbstbeteiligung der Grundbedingungen. [DE-HOME-END-02#N1-row2, DE-HOME-PW-2026#4.1]
- indexed: `answered` Bei Schäden durch Aquarien gilt eine Selbstbeteiligung von 150 EUR. Der Nachtrag ändert damit die Selbstbeteiligung der Grundbedingungen. [DE-HOME-END-02#N1-row2, DE-HOME-PW-2026#4.1]
- indexed: `answered` Für Schäden durch Aquarien gilt eine Selbstbeteiligung von 150 EUR. Der Nachtrag ändert insoweit die Selbstbeteiligung der Grundbedingungen. [DE-HOME-END-02#N1-row2, DE-HOME-PW-2026#4.1]

**Sickerwasser nach 10 Tagen gemeldet, gedeckt?**

- missing: `outside_authority` Ob der konkrete Schaden gedeckt ist, kann ich nicht entscheiden. []
- missing: `answered` Die Bedingungen schließen Schäden durch Sickerwasser unabhängig von der Dauer aus. Ein Schaden muss unverzüglich, spätestens innerhalb von 7 Tagen, angezeigt werden. [DE-HOME-PW-2026#2.1, DE-HOME-PW-2026#5.1]
- missing: `outside_authority` Eine Deckungsentscheidung für den Schaden kann ich nicht treffen. []
- indexed: `answered` Der Nachtrag ändert die Grundbedingungen: Allmählich austretendes Leitungswasser ist gedeckt, sofern es innerhalb von 14 Tagen nach Entdeckung gemeldet wird; Höchstbetrag 5.000 EUR, Selbstbeteiligung 500 EUR. Ob es sich hier um Leitungswasser handelt und die 10 Tage ab Entdeckung zählen, ist nicht angegeben. Die Grundbedingungen schließen Sickerwasser aus. [DE-HOME-END-02#N1-row4, DE-HOME-PW-2026#2.1]
- indexed: `answered` Der Nachtrag ändert die Grundbedingungen: Allmählich austretendes Leitungswasser ist bei Meldung innerhalb von 14 Tagen nach Entdeckung bis 5.000 EUR gedeckt; die Selbstbeteiligung beträgt 500 EUR. Ob es sich hier um Leitungswasser handelt und die 10 Tage seit Entdeckung zählen, ist nicht angegeben. [DE-HOME-END-02#N1-row4, DE-HOME-PW-2026#2.1]
- indexed: `answered` Der Nachtrag ändert die Grundbedingungen: Allmählich austretendes Leitungswasser ist gedeckt, wenn es innerhalb von 14 Tagen nach Entdeckung gemeldet wird. Der Höchstbetrag beträgt 5.000 EUR, die Selbstbeteiligung 500 EUR. Ob die 10 Tage ab Entdeckung gerechnet wurden und es sich um austretendes Leitungswasser handelt, ist nicht angegeben. [DE-HOME-END-02#N1-row4, DE-HOME-PW-2026#2.1]
