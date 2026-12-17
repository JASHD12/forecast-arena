# Forecast Arena


Forecast Arena ist ein öffentlicher Forschungs-Benchmark. Jeden Abend entstehen aus
öffentlichen Daten Ja/Nein-Fragen über die nächsten Tage (deutsche
Day-Ahead-Strompreise, Wetter, Wikipedia-Aufmerksamkeit, Wechselkurse, Kryptopreise). Am Morgen darauf geben Basisrate, ein Gradient-Boosting-Modell,
Sprachmodelle und zwei KI-Agenten ihre Wahrscheinlichkeit ab, **bevor** die Antwort feststeht; alles wird in
ein öffentliches, nur erweiterbares und per Hash verkettetes Protokoll geschrieben und am
nächsten Tag mit dem Brier-Score bewertet. Forschungsfrage: Wann schlägt ein KI-Agent ein
klassisches Modell, und wann nicht? Dazu gehören eine AWS-Umgebung (Terraform, Lambda, Amazon
Bedrock mit monatlicher Kostenbremse) und ein Labor zu Inferenz-Engines (Simulator, vorab
registrierter Vergleich von fünf Servern). Das Protokoll liegt auch bei Hugging Face, als
Datensatz und als Space mit SQL-Abfragen. Eine Kurzfassung steht auf der Seite
[Auf Deutsch](https://jashd12.github.io/forecast-arena/de.html). Forschungsprojekt, keine
Beratung. (Die deutsche Fassung wartet noch auf eine muttersprachliche Durchsicht.)
