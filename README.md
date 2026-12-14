# wind_study：九江市图书馆冬季局地强风 · CFD 前处理

当前阶段：**PREPARE_ONLY**。本目录不提交作业、不启动求解器、不占用许可、不生成生产网格。
任务书原文：`input/raw/Jiujiang_Wind_CFD_taskbook_v1.0.md`（只读）。本轮汇报：`PREP_REPORT.md`。

## G1 街区复核

从项目目录直接打开 [交互地图](geometry/g1_view.html)。三维视图支持旋转和楼栋点选，平面视图支持拖动，截图叠合读取原路径的 `input/raw/site.webp`。本地保留原范围的 z19 影像时，叠合视图还能勾选高清底图。高度情景切换只改变显示。详见 [复核报告](geometry/g1_report.md) 和 [基准 STL](geometry/stl/G1_BASE.stl)。

[本轮三维总览快照](geometry/g1_overview.png) 中，橙色为图书馆，深青色为中基学府，蓝紫色为对面遮挡组，黄色为地面样区。快照不随重建更新。

G1 从九江市图书馆原 OSM 形心起算，局部 +x 的真方位角约 93.82°。图书馆含退台，桥面和门楣下方留空。用 `windlib.geometry.building_solid` 读取分层实体。直接把所有轮廓从地面拉到 h 会封闭通道。楼高及开口仍需现场核实，当前算例和探针导出继续使用 G0。

在仓库根目录使用 Python 3.8 及以上版本。离线重导出仅依赖标准库。

```powershell
python -B scripts/build_g1.py --from-site
python -B scripts/verify.py
```

从原始地图重建时，将 [江西省 CMAB 包](https://ndownloader.figshare.com/files/53795066) 保存为 `input/fetched/cache/cmab/jiangxi.zip`，按报告核对 SHA256。保留仓库中的 OSM 版本。原候选筛选参数在 `config/g1_inputs.json`，修订和证据在 `config/g1_review.json`，最终模型为 `config/site_g1.json`。源数据变化后需要重新对应空间排序生成的旧 ID。

```powershell
python -B scripts/extract_cmab.py
python -B scripts/build_g1.py
```

用于比对的 Google 影像不随仓库分发。如需在本地核对，可用带 Pillow 的 Python 执行 `python -B scripts/fetch_map.py --skip-osm --source google --zoom 19 --half-size-m 400`。在线影像版本可能变化，重新下载前请保留本地底图和坐标文件。

## G0 快速重建与验证

原始 G0 使用 STAR-CCM+ 19.02 自带的 Python 3.10（含 numpy、matplotlib）。本次 G1 复核使用 Python 3.14.9。G0 缺少 matplotlib 时会跳过预览图。

```powershell
$py = 'python'
& $py -B scripts\build.py      # 离线构建：重新生成 geometry/ cases/ reports/ input/sources.csv
& $py -B scripts\verify.py     # 只读验证，包括 G1 单元测试、几何、消融配对、哈希和 PREPARE_ONLY 约束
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

## G0 约定

- 单位 SI，文本 UTF-8，路径为相对路径，对象 ID 固定（LIB、T1–T3、S1）。
- 局部坐标：原点在截图像素 (911,627)，x 沿道路指向画面右上，y 垂直道路指向运动场，z 向上。**x 轴真方位角 β 未标定**，所以算例名只用相对角 `REL_m060 … REL_p180`（δ = θ − β），图上不画北针。
- 风向 θ 指风从何处吹来，从真北顺时针计。见 `scripts/windlib/transforms.py:wind_to_local`。
- 缺失数据写 `NA`，不写 0。落进实体的探针标为无效，不移动。
- G0 是概念模型，只能用于机理试验，**不能复原现场**。
