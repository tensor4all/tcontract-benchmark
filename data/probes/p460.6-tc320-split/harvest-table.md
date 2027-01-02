BEFORE merge base: `1e2b24d1b504cfd065f23c428d91bab3ddfff75b`
AFTER tcontract-rs#320 head: `29bfcc1e5eea56146e1ccc68eec35b982fa7096c`

| T | dtype | case | m x n x k x batch | before ns | after ns | after/before | gate | rounds | repeated | MHz med (before min-max / after min-max) | host / nproc | jobs |
| ---: | --- | --- | --- | ---: | ---: | ---: | --- | ---: | --- | --- | --- | --- |
| 1 | c64 | `batch_gemm_many_small` | 16x16x16x4096 | 6324618.00 | 6408195.00 | 1.0132 | PASS | 3 | no | 2979 (2979-2981 / 2979-2979) | EVO-X2 / 16 | 11256 |
| 1 | f64 | `batch_gemm_many_small` | 16x16x16x4096 | 1088515.50 | 1086969.00 | 0.9986 | PASS | 3 | no | 2978 (2978-2979 / 2977-2981) | EVO-X2 / 16 | 11256 |
| 1 | f64 | `gemm_n16` | 16x16x16x1 | 330.41 | 328.02 | 0.9928 | PASS | 3 | no | 2986 (2985-2988 / 2981-2987) | EVO-X2 / 16 | 11256 |
| 4 | c64 | `batch_gemm_many_small` | 16x16x16x4096 | 1701018.00 | 1657529.00 | 0.9744 | PASS | 3 | no | 2973 (2971-2974 / 2970-2980) | EVO-X2 / 16 | 11257 |
| 4 | f64 | `batch_gemm_many_small` | 16x16x16x4096 | 285999.43 | 286949.43 | 1.0033 | PASS | 3 | no | 2971 (2963-2975 / 2965-2974) | EVO-X2 / 16 | 11257 |
| 4 | f64 | `gemm_n16` | 16x16x16x1 | 364.41 | 353.17 | 0.9692 | PASS | 3 | no | 2493 (2493-2496 / 2492-2496) | EVO-X2 / 16 | 11257 |
