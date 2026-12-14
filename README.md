# wind_study：九江市图书馆冬季局地强风 · CFD 前处理

当前阶段：**PREPARE_ONLY**。本目录不提交作业、不启动求解器、不占用许可、不生成生产网格。
任务书原文：`input/raw/Jiujiang_Wind_CFD_taskbook_v1.0.md`（只读）。本轮汇报：`PREP_REPORT.md`。

## 快速重建与验证

解释器：本机没有系统 Python，使用 STAR-CCM+ 19.02 自带的 Python 3.10（含 numpy、matplotlib）。任何 Python ≥ 3.8 都能运行；没有 matplotlib 时只会跳过预览图。

```powershell
$py = 'C:\Program Files\Siemens\19.02.013\STAR-CCM+19.02.013\star\lib\python\python.exe'
cd D:\wind_study
& $py -B scripts\build.py      # 离线构建：重新生成 geometry/ cases/ reports/ input/sources.csv
& $py -B scripts\verify.py     # 只读验证：51 项单元测试、几何、消融配对、哈希比对、PREPARE_ONLY 约束
```

从空目录重建：只需 `config/`、`scripts/`、`tests/`、`templates/`、`jobs/` 和 `input/raw/`，再运行 `build.py`，其余文件都会重新生成。重复运行结果逐字节一致（已验证）。`build.py` 从不写 `results/`；示例算例目录里只要出现非生成文件（如 .sim 或日志），就整体跳过，不覆盖。

## 目录

| 位置 | 内容 |
|---|---|
| `input/raw/` | 原始截图 `site.webp`（1914×952）、任务书（只读） |
| `input/sources.csv` | 来源、日期、坐标系、单位、sha256、可信度 |
| `config/` | `site_g0.json`（任务书 G0 原文）、`site_meta.json`（坐标变换、高度区间）、`flow.json`（物性/ABL/湍流/边界）、`roughness.json`、`vegetation_inactive.json`、`mesh.json`、`probes.json`、`cases.json`（算例矩阵和消融配对）、`overrides.json`（覆盖记录，当前为空） |
| `geometry/` | 对象清单、检查报告、各变体 STL（`stl/G0_<变体>.stl`，每栋楼一个 solid）、预览图、来流方向图、探针点 |
| `scripts/` | `windlib/`（坐标与风向、几何、ABL、域与网格估算、后处理、算例展开）、`build.py`、`verify.py`、`analyze.py`（后续轮次的后处理 CLI）、`env_check.ps1/.sh` |
| `tests/` | 单元测试和合成数据测试（`python -m unittest discover -s tests -t tests`） |
| `templates/starccm/` | STAR-CCM+ 18.02 建模宏模板（已用 javac 编译检查，从未在 STAR 中执行） |
| `cases/` | `manifest.csv/json`（40 个算例）、`common/` ABL 剖面表、P0 与 P1 的示例输入 |
| `jobs/` | 本机和 Setonix 作业模板（缺省即退出）、资源申请草案 |
| `reports/` | 环境清单、资源估算、ABL 自检、消融检查、验收清单、构建日志和哈希清单 |

## 约定

- 单位 SI，文本 UTF-8，路径为相对路径，对象 ID 固定（LIB、T1–T3、S1）。
- 局部坐标：原点在截图像素 (911,627)，x 沿道路指向画面右上，y 垂直道路指向运动场，z 向上。**x 轴真方位角 β 未标定**，所以算例名只用相对角 `REL_m060 … REL_p180`（δ = θ − β），图上不画北针。
- 风向 θ 指风从何处吹来，从真北顺时针计。见 `scripts/windlib/transforms.py:wind_to_local`。
- 缺失数据写 `NA`，不写 0。落进实体的探针标为无效，不移动。
- G0 是概念模型，只能用于机理试验，**不能复原现场**。
