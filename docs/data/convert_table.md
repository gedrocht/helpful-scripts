# convert_table.py

Converts tables between CSV, TSV and JSON, or into a Markdown table. The original stays as it is.

```sh
python3 scripts/data/convert_table.py sales.csv --to json
python3 scripts/data/convert_table.py export.json -o export.csv --excel
python3 scripts/data/convert_table.py *.tsv --to csv
```

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more `.csv`, `.tsv`, `.json`, `.jsonl` or `.ndjson` files | |
| `--to` | The type of the result: `csv`, `tsv`, `json`, `jsonl` or `md` | From the name in `--output` |
| `--numbers` | In JSON, writes columns that hold only numbers as numbers | Off: everything from a CSV file is text |
| `--separator` | What goes between the columns of a CSV result: `comma`, `semicolon`, `tab` or `bar` | `comma` |
| `--input-separator` | What is between the columns of the original, if it is recognized wrongly | Found out by itself |
| `--excel` | Marks a CSV result so that Excel shows letters with accents correctly | Off |
| `-o`, `--output` | The output file, or an existing folder to put it in | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

In a country that writes 1,5 for one and a half, Excel expects `--separator semicolon`.

## Good to know

- The first row of a CSV file has to hold the names of the columns. Empty names become `column 3`, and a name that is used twice gets a number.
- `--numbers` leaves a whole column as text if one value in it isn't a plain number. Codes such as `007` and numbers of more than 15 digits aren't, because they would change. Zeros at the end of a fraction aren't kept, so leave the option off for version numbers such as `3.10`. Empty values become `null` in a column of numbers.
- JSON has to be a list of objects, or an object with one such list in it. A value that is itself a list or an object is written into the CSV cell as JSON.
- Results are always UTF-8. A file that isn't is read as text from an older Windows program, with a note.
- Excel files (`.xlsx`) can't be read. Save them as CSV first.
- The whole table has to fit in memory, which takes about 20 times the size of the file: 1 GB for a file of 50 MB.
- JSON numbers with more than about 16 digits after the point are rounded.
