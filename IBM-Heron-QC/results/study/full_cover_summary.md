# Full-cover study summary

Jobs: **9**  |  Paired NCT/trie comparisons: **4**

## Per-method jobs

| benchmark | method | backend | shots | match | unrouted G/D/Q | ISA G/D/Q | job_id |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| misex1 | nct | ibm_kingston | 256 | False | 3775/1220/72 | 10960/2433/77 | dchc409nofks73cid8a0 |
| misex1 | trie | ibm_kingston | 256 | False | 2419/1148/51 | 6653/2257/55 | dchc4shnofks73cid9hg |
| rd53 | nct | ibm_kingston | 256 | True | 8019/3166/129 | 24921/6267/136 | dchlbie3bgfs73dmah6g |
| rd53 | trie | ibm_kingston | 256 | True | 4130/1973/71 | 13325/4150/77 | dchlbke3bgfs73dmahc0 |
| rd53 | nct | ibm_kingston | 256 | True | 8019/3166/129 | 24921/6267/136 | dchlc94f4m3s73cc39cg |
| rd53 | trie | ibm_kingston | 256 | True | 4130/1973/71 | 13325/4150/77 | dchlcd1kg2os73eia890 |
| misex1 | nct | ibm_kingston | 256 | False | 3775/1220/72 | 10960/2433/77 | dchleo4s3rfc73b8a6r0 |
| misex1 | trie | ibm_kingston | 256 | False | 2419/1148/51 | 6653/2257/55 | dchleq9kg2os73eiaavg |
| misex1 | trie | ibm_kingston | 256 |  | 2419/1148/51 | 6653/2257/156 | — |

## Paired NCT vs trie

| benchmark | ΔG (trie-nct) | ΔD | ΔQ | nct match | trie match |
| --- | ---: | ---: | ---: | --- | --- |
| misex1 | -1356 | -72 | -21 | False | False |
| rd53 | -3889 | -1193 | -58 | True | True |
| rd53 | -3889 | -1193 | -58 | True | True |
| misex1 | -1356 | -72 | -21 | False | False |
