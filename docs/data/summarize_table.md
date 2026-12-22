# summarize_table.py

Shows what is in a table without opening it: its columns, how full they are, and their lowest, highest and most common values. It changes nothing.

```sh
python3 scripts/data/summarize_table.py orders.csv
```

```
orders.csv: 1,204 rows, 3 columns

  date
    1,204 filled, 0 empty, 311 different
    dates from 2021-01-04 to 2021-12-30
    most common: 2021-11-26 (41), 2021-12-06 (22), 2021-12-13 (17)

  amount
    1,199 filled, 5 empty, 640 different
    numbers from 2.5 to 1,480, average 38.4, total 46,041.6
    most common: 25 (58), 10 (44), 50 (31)

  country
    1,204 filled, 0 empty, 1 different
    always NL
```

It takes one or more `.csv`, `.tsv`, `.json`, `.jsonl` or `.ndjson` files and has no other options.

## Good to know

- A column counts as numbers only if every value in it is a plain number, such as `12` or `-3.50`. `1,200`, `$5` and `007` aren't.
- Dates have to be written as `2021-12-30`, with or without a time after it.
- Averages and totals are rounded to two decimals.
- Values are cut off after 40 characters.
- What it can read is the same as for [convert_table](convert_table.md#good-to-know).
