# 资源申请草案（尚未申请，等待项目负责人确认）

单元数只是设计阶段的估算，见 `reports/resource_estimate.md`。本站和本后端没有 RANS 历史记录，**内存、耗时和核时都填“待试算”**，不编造。

| 项目 | P0 + P1（粗网格） | 后续中网格（P3/P4，单个算例） | 依据 |
|---|---|---|---|
| 估算单元数 | 0.45 M – 8.7 M | 1.4 M – 27.8 M | `reports/resource_estimate.json` |
| 运行位置 | 本机（24 物理核，64 GB）优先 | Setonix 1 节点（128 核）起步，或本机 | 本机没有调度器，Setonix 账户 UNKNOWN |
| 核数 | 16–24（本机物理核） | 64–128 | 每进程约 5–20 万单元的常见范围；**待 P1 校准** |
| 内存 | 待试算（本机上限 64 GB） | 待试算 | P1 实测峰值内存 ÷ 单元数 |
| walltime | 待试算 | 待试算 | P1 实测每 100 步耗时 |
| 存储 | 待试算；只保留最终 .sim 和探针 CSV | 待试算 | — |
| 许可 | STAR-CCM+ 18.02，许可方式 UNKNOWN | 同左 | `reports/env_inventory.md` |

模板：
- `jobs/local_starccm_TEMPLATE.ps1`：本机只生成设置文件 .sim。需替换 `__STARCCM_EXE__`，并设置 `$env:WIND_RUN_APPROVED=<case_id>`，否则立即退出。
- `jobs/setonix_starccm_TEMPLATE.slm`：任何 `__PLACEHOLDER__` 未替换、未设置 `WIND_RUN_APPROVED`、或未从环境变量取得 `STARCCM_PODKEY` / `CDLMD_LICENSE_FILE` 时立即退出。结果写入新的 `results/<case>/<jobid>/`，目录已存在时退出，不覆盖。不含自动提交循环。
