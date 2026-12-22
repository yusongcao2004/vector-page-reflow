# Vector page reflow

[English](README.md) · [简体中文](README.zh-CN.md) · Deutsch

An einer Küchenwaage zeige ich, wie ein PDF-Zuschnitt richtig aussehen kann, während die Datei trotzdem noch die ganze Quellseite enthält. Mein Beispielmesswert liegt anfangs acht Gramm zu niedrig, und die Abweichung halbiert sich jede Sekunde. Ich verschiebe den Absatz, die Formel und die Vier-Sekunden-Kurve auf eine kürzere Seite mit zwei Spalten. Der Text bleibt auswählbar und die Kurve bleibt ein Vektorpfad. [Die fertige Seite öffnen](expected.pdf).

## Das Beispiel ausführen

Ich habe das Beispiel auf macOS mit Python 3.9 und 3.14 getestet. Es nutzt nur die Python-Standardbibliothek. Im Wurzelverzeichnis des Repositorys führe ich diese Befehle in einer POSIX-Shell aus.

```sh
mkdir -p out
"${PYTHON:-python3}" -B make_page.py out/source.pdf
"${PYTHON:-python3}" -B reflow.py out/source.pdf layout.json out
"${PYTHON:-python3}" -B check_piece.py out/source.pdf layout.json formula out/formula.pdf
```

In `out/reflowed.pdf` steht die Kurve links und die Erklärung rechts. Außerdem speichere ich in `out` für jeden der drei ausgewählten Blöcke ein eigenes PDF. In `layout.json` gibt `crop` den linken, unteren, rechten und oberen Rand auf der Quelle an. Die zwei Zahlen in `at` legen die untere linke Ecke des Zuschnitts auf der neuen Seite fest. Beides messe ich in PDF-Punkten von der unteren linken Ecke der jeweiligen Seite aus.

Der Exporter verwendet beim Schreiben der PDFs `.reflow-work` im Ausgabeverzeichnis. Bleibt dieser Ordner nach einem erzwungenen Abbruch zurück, behalte ich ihn zur Wiederherstellung und führe den Export in einem neuen Ausgabeverzeichnis aus.

## Die Tests ausführen

```sh
tests/run.sh
```

Ich prüfe alle drei Zuschnitte gegen ihre Zeichenbefehle in der Quelle und vergleiche die kombinierte Ausgabe Byte für Byte mit `expected.pdf`. Der Test gibt eine erwartete Ablehnung für einen Formelzuschnitt aus, der noch das ganze Blatt mitträgt. Wenn Popplers `pdftoppm` im Pfad liegt, vergleiche ich zusätzlich die gerenderten Bereiche bei 144 dpi. Über `PYTHON` kann ich den Interpreter wählen. [Die fehlgeschlagene Prüfung nachvollziehen](crop-check.md).

## Umfang

Den Reader habe ich für das Einseitenformat gebaut, das `make_page.py` erzeugt. Ich vertraue den in der Quelle angegebenen Blockgrenzen und verschiebe nur ganze Blöcke.
