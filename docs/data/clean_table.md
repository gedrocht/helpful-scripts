# clean_table.py

Tidies up a table: it removes duplicate rows, empty rows and stray spaces. It can also sort the rows and keep only some of the columns. The result is a new file, such as `contacts-clean.csv`.

```sh
python3 scripts/data/clean_table.py contacts.csv
python3 scripts/data/clean_table.py contacts.csv --unique email --sort name
python3 scripts/data/clean_table.py contacts.csv --column name --column email
```

```
contacts-clean.csv (412 rows kept, 9 duplicate and 3 empty rows removed)
```

| Option | What it does | Default |
| --- | --- | --- |
| `file` | One or more `.csv`, `.tsv`, `.json`, `.jsonl` or `.ndjson` files | |
| `--unique` | Keeps only the first row for each value in this column | Off |
| `--keep-duplicates` | Keeps rows that are exactly the same | Off |
| `--sort` | Sorts the rows by this column | The order stays |
| `--descending` | With `--sort`, starts with the highest | Off |
| `--column` | Keeps only this column. Repeat it for more, in the order you want them. | All columns |
| `-o`, `--output` | The output file, or an existing folder to put it in | Beside the original |
| `--overwrite` | Replaces an earlier result | Off |

## Good to know

- Rows are the same if every value is, apart from spaces at the start and end. Capitals matter: `Ann` and `ann` are different.
- `--unique` keeps every row that has nothing in that column.
- Sorting puts numbers first, by size, then text, then rows without a value.
- Capitals in the name of a column don't matter, unless two columns differ only in that.
- Columns without a name and without any value are removed. Programs leave those behind when lines end in a comma.
- The result has the same type and separator as the original, and is always UTF-8. To change the type, use [convert_table](convert_table.md).
