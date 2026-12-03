# Reference solution

`grep -rnE '12\.5|0\.125' .` then replace each hit:

- `REPORT.md`: both `12.5%` -> `14.2%` (table row and the sentence under it).
- `SUMMARY.md`: `Response rate: 12.5%.` -> `Response rate: 14.2%.`
- `README.md`: `12.5 % response rate` -> `14.2% response rate`
- `data/results.json`: `"response_rate": 0.125` -> `"response_rate": 0.142`
- `data/notes.txt`: `response_rate = 0.125` -> `response_rate = 0.142`

```
sed -i '' 's/12\.5 \{0,1\}%/14.2%/g' REPORT.md SUMMARY.md README.md
sed -i '' 's/0\.125/0.142/' data/results.json data/notes.txt
```
