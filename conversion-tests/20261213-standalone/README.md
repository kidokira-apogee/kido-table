# 2026-12-13 standalone conversion test

- Input: `20261213(2).xlsx`
- Input SHA-256: `c54053be849415b30478d885a847e3162fffc8719b9801178f35de6efcdc476b`
- Races: 12
- Horses: 181
- Archive: gzip-compressed JSON, Base64 text split into 9 part(s)
- This is an isolated test package. It is not a publication release.
- The original Excel workbook is deliberately excluded from the GitHub transfer package.
- `index.json` is an isolated test manifest; production `data/races/index.json` is not changed.
- `race.direction` remains null because it is not explicitly present in the workbook.
- Unmapped DATA values are retained as sparse source cells with original Excel coordinates under `horse.sourceRaw.dataBlock.rows`.

## Reproduction

```bash
python convert_excel.py /path/to/20261213(2).xlsx --output ./output
```

The converter uses `openpyxl`. It records source SHA-256, output hashes, per-part SHA-256 and Git blob SHA-1, and performs source-to-output identity checks.
