# GDPR verification: teacher graphs vs. the authorities' decisions

Teacher: same FIRACO prompt and schema as the US cases (`configs/prompts/teacher_firaco_gdpr.txt`), GDPR text as the source, operative date = decision date. Scored against `data/gdpr_cases/ground_truth.json`. Articles 1–4 and 51–99 (scope, definitions, authorities, remedies, fines) are left out of the teacher's articles, as 58/83/84 are left out of the authority's.

| Set | Cases | Non-compliant | Same violation type | Articles found (recall) | Teacher's violated articles the authority also cited (precision) | All authority articles found |
|---|--:|--:|--:|--:|--:|--:|
| all | 30 | 30/30 | 27/30 | 86% | 43% | 22/30 |
| easy | 8 | 8/8 | 7/8 | 88% | 15% | 7/8 |
| medium | 11 | 11/11 | 9/11 | 92% | 36% | 9/11 |
| hard | 11 | 11/11 | 11/11 | 83% | 69% | 6/11 |

Counting every GDPR article the teacher **cited** in its rules (not only those it found violated): recall 88%, precision 36%. Counting violated **or partial**: recall 87%, precision 41%.

## Per case

| Case | Tier | Country | Authority's articles | Teacher: violated | Missed | Extra | Type | Conclusion |
|---|---|---|---|---|---|---|---|---|
| GE1 | easy | Poland | [31] | [5, 6, 13, 14, 31] | – | [5, 6, 13, 14] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GE2 | easy | Spain | [5] | [5, 6, 7, 12, 13, 25, 32] | – | [6, 7, 12, 13, 25, 32] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GE4 | easy | Spain | [13] | [5, 12, 13, 24, 31] | – | [5, 12, 24, 31] | yes | non-compliant, non-compliant, non-compliant, non-compliant, conditional, compliant |
| GE5 | easy | Germany | [38] | [37, 38, 39] | – | [37, 39] | yes | non-compliant, non-compliant, non-compliant, non-compliant |
| GE6 | easy | Spain | [6] | [5, 6, 14, 24, 25, 28, 32] | – | [5, 14, 24, 25, 28, 32] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GE7 | easy | Romania | [33] | [5, 6, 9, 13, 24, 25, 26, 33, 34] | – | [5, 6, 9, 13, 24, 25, 26, 34] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GE8 | easy | Czech Republic | [12] | [5, 12, 15, 18, 24, 25] | – | [5, 15, 18, 24, 25] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GE10 | easy | Italy | [28] | [5, 6, 9, 12, 17, 25] | [28] | [5, 6, 9, 12, 17, 25] | no | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GH1 | hard | Sweden | [5, 9, 35, 36] | [5, 6, 7, 9, 35, 36] | – | [6, 7] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GH2 | hard | Belgium | [5, 6, 12, 17] | [5, 9, 12, 14, 17, 31] | [6] | [9, 14, 31] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GH3 | hard | Finland | [5, 7, 12, 21, 24, 28] | [5, 6, 7, 12, 13, 15, 21, 25, 28] | [24] | [6, 13, 15, 25] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GH4 | hard | Spain | [5, 6, 12, 13, 21] | [5, 6, 7, 12, 13, 21, 31] | – | [7, 31] | yes | non-compliant, non-compliant |
| GH5 | hard | Italy | [5, 12, 13, 14, 28, 35] | [5, 12, 13, 24, 26, 35] | [14, 28] | [24, 26] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, conditional |
| GH6 | hard | France | [5, 6, 9, 12, 13, 28, 32, 33] | [5, 6, 9, 13, 25, 32, 33] | [12, 28] | [25] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GH7 | hard | Italy | [5, 6, 7, 12, 13, 15, 17, 21, 24, 25] | [5, 6, 7, 14, 17, 21, 25] | [12, 13, 15, 24] | [14] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GH8 | hard | Romania | [12, 15, 32, 33] | [5, 6, 12, 15, 32, 33, 34] | – | [5, 6, 34] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GH9 | hard | Belgium | [5, 24, 32, 35] | [5, 24, 25, 32, 35] | – | [25] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, compliant |
| GH10 | hard | Italy | [5, 12, 21, 24] | [5, 12, 21, 24, 25] | – | [25] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GH11 | hard | Poland | [5, 24, 29, 32] | [5, 24, 25, 28, 29, 32] | – | [25, 28] | yes | non-compliant, non-compliant, non-compliant, non-compliant, conditional |
| GM1 | medium | Poland | [33, 34] | [5, 28, 32, 33, 34] | – | [5, 28, 32] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GM2 | medium | Italy | [5, 28] | [5, 9, 28, 29, 32] | – | [9, 29, 32] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GM3 | medium | Spain | [6, 13, 14] | [5, 6, 7, 12, 13, 14, 31] | – | [5, 7, 12, 31] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GM4 | medium | Spain | [5, 13] | [5, 12, 13] | – | [12] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GM5 | medium | Germany | [12, 13] | [5, 13, 14, 21, 25, 35] | [12] | [5, 14, 21, 25, 35] | no | non-compliant, non-compliant, non-compliant, conditional, conditional |
| GM6 | medium | Luxembourg | [37, 38, 39] | [13, 14, 37, 38, 39] | – | [13, 14] | yes | non-compliant, non-compliant, non-compliant, non-compliant, conditional |
| GM7 | medium | Italy | [5, 6] | [5, 24, 25, 28, 32] | [6] | [24, 25, 28, 32] | no | non-compliant, non-compliant, non-compliant, non-compliant, conditional, compliant, non-compliant |
| GM8 | medium | Romania | [29, 32] | [5, 24, 25, 29, 32] | – | [5, 24, 25] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, conditional |
| GM9 | medium | Poland | [37, 38] | [5, 37, 38] | – | [5] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, compliant, non-compliant |
| GM10 | medium | Italy | [5, 17, 21] | [5, 6, 12, 17, 21, 24, 25] | – | [6, 12, 24, 25] | yes | non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant, non-compliant |
| GM11 | medium | United Kingdom | [5, 32] | [5, 9, 25, 28, 30, 32, 35, 44, 45, 46, 47, 48, 49] | – | [9, 25, 28, 30, 35, 44, 45, 46, 47, 48, 49] | yes | non-compliant, compliant, conditional |
