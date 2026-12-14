# 本轮汇报 · PREPARE_ONLY（2026-12-14）

依据任务书 v1.0 第 1–5 节和第 8 节完成准备，第 6–7 节只编写脚本和清单。目录名按用户要求用 `wind_study/`（任务书原名 `jiujiang_wind/`），位于 `D:\wind_study`。

```text
准备状态    概念模型可用；现场模型待核实；P0/P1 输入已备齐，但申请最小试算前有 3 项阻塞需确认（见“等待确认”）
已生成      见下方“已生成”
实际检查    见下方“实际检查”
场地误差    ① x 轴真方位 β 未标定  ② 遮挡物缺失与楼高未核实  ③ 截图量测的轮廓/比例误差和影像时相
计算环境    STAR-CCM+ 18.02.010-R8（本机）；无调度器；24 核 / 64 GB；许可与 Setonix 账户 UNKNOWN
首批建议    P0_EMPTY_REL_p000_U4_Mc → 通过后才做 P1_BASE_REL_p000_U4_Mc（粗网格 0.45–8.7 M 单元，本机 16–24 核）
执行记录    已提交作业 0；已启动求解器 0；未检出许可
等待确认    许可方式、地面粗糙壁面方案、在 GUI 中补录宏第 8 步；之后才申请运行 P0
```

## 已生成

离线构建和验证（解释器见 README）：

```powershell
$py = 'C:\Program Files\Siemens\19.02.013\STAR-CCM+19.02.013\star\lib\python\python.exe'
& $py -B scripts\build.py    # 重新生成 37 个派生文件，重复运行逐字节一致
& $py -B scripts\verify.py   # 只读，9/9 项通过
```

| 类别 | 路径 |
|---|---|
| 汇报与说明 | `README.md`、`PREP_REPORT.md`、`reports/env_inventory.md`、`reports/checklist.md` |
| 原始资料 | `input/raw/site.webp`、`input/raw/Jiujiang_Wind_CFD_taskbook_v1.0.md`（只读），`input/sources.csv`（sha256、可信度） |
| 配置 | `config/site_g0.json`（任务书原文）、`site_meta.json`、`flow.json`、`roughness.json`、`vegetation_inactive.json`、`mesh.json`、`probes.json`、`cases.json`、`overrides.json` |
| 几何 | `geometry/g0_preview.png`、`g0_directions.png`、`g0_check_report.md`、`g0_objects.csv`、`stl/G0_{BASE,LOW,REMOVE,OPEN_OPP,COMBINED,TREE,BASE_TWRp20,BASE_TWRm20}.stl`、`probes/*.csv` |
| 算例 | `cases/manifest.csv`（40 个，含复用标记）、`cases/common/abl_profile_U{2,4,6}.csv`、`cases/P0_EMPTY_REL_p000_U4_Mc/`、`cases/P1_BASE_REL_p000_U4_Mc/`（case.json、case.properties、inlet_local.csv） |
| 后端模板 | `templates/starccm/BuildCase_TEMPLATE.java` |
| 作业与预算 | `jobs/local_starccm_TEMPLATE.ps1`、`jobs/setonix_starccm_TEMPLATE.slm`、`jobs/resource_request.md`、`reports/resource_estimate.md` |
| 脚本与测试 | `scripts/windlib/*`、`build.py`、`verify.py`、`analyze.py`、`env_check.ps1/.sh`、`tests/*`（51 项） |

## 实际检查

**已通过**（日志：`reports/build_log.json`，以及运行 `scripts/verify.py` 的终端输出）
- 51 项单元测试：
  - 风向符号：β=90° 时北风 (0,−1,0)、东风 (−1,0,0)、东北风 (−0.7071,−0.7071,0)；θ=β 时 (−1,0,0)；模长为 1；角度跨 0°/360°/±180°。
  - 像素↔局部坐标互逆，208 px = 100 m，坐标系为右手系。
  - 几何闭合：开口边、翻转面、缺面、凹多边形三角化、自交、点落在边上、mm/m 混淆都能检出。
  - ABL 回代：u★=0.4638、k=0.7170、ε(10)=0.02362、U(1.5)=2.027、U(80)=6.323，U(zref)=Uref，满足平衡恒等式。
  - 样区掩膜与面积加权。
  - 合成数据分解：任务书算例 ΔK=0.60、A=0.30、S=0.30；另测两侧静风、对面接近 0、无有效点得 NA、REF 两侧不对称、I 项。
  - 消融配对能抓出多删的楼和设置漂移；用合成导出文件跑通后处理全链路；P0 漂移判据。
- G0 几何：5 个实体全部闭合，法向朝外，体积 = 面积 × 高；无自交、无重复点、无相互穿插。包围盒 205 × 239 × 78 m。最窄楼间距 LIB–T1 24.4 m，在 0.75 m 网格下约 33 个单元。5 个样区都不压楼。
- 消融检查：6 组配对都只改变声明的那一项，设置无差异。
- 阻塞率：0–355° 全方向最大 2.11 %（按 height_high），低于 3 %。
- 构建可重复（两次构建哈希相同）。示例算例目录里放入外来 .sim 后，构建跳过该目录、不覆盖。
- 作业模板：`bash -n` 和 PowerShell 解析均无语法错误。Slurm 模板直接运行时以 exit 2 中止（占位符未替换），本机模板在缺少可执行路径时中止。
- STAR 宏：javac 17.0.4.1 对照本机 STAR 18.02 的 jar 编译通过，只有弃用警告（`setBasis0/1`）。

**未通过**：无。

**未执行**（及原因）
- 截图叠加核对：内置 Pillow 不能解码 WebP。请另存一份 1914×952 的 PNG 到 `input/raw/site.png`，重跑 `build.py` 即可自动生成 `geometry/g0_overlay_on_site.png`。
- 宏在 STAR-CCM+ 中实际执行，以及网格生成与质量检查（负体积、非正交、y+ 等）：本轮禁止启动客户端和生成网格。
- P0 剖面漂移、质量守恒、收敛、网格和域敏感性：都需要求解。
- 许可可用性、Setonix 账户/分区/配额：本轮不检出许可，也不登录集群。
- G1 现场模型：没有测绘底图、控制点和楼高资料。

## 场地误差（按影响排序）

1. **β 未标定**。所有方向只能用相对角，无法把区域冬季偏北—东北风先验 [1] 对应到算例。需要 ≥3 个分散的地面控制点（WGS84/UTM 50N，注意 GCJ-02 偏移），或现场用罗盘读取道路方位。
2. **遮挡物缺失和楼高**。G0 没有行道树、对面围墙、天桥、其余住宅，S1 也不在 O_across 的正上游。T1–T3 的 78/78/60 m 是测试参数。这一项直接决定 H3（对面遮蔽）和 H1（塔楼下洗）能否被区分。需要楼栋层数/图纸和对面沿街照片。
3. **截图量测和时相**。比例尺 0.481 m/px 是目测值。Google Earth 3D 画面里高楼屋顶相对落地轮廓有偏移，轮廓误差可达数米。影像日期字符串 `11/7/2023` 与观察冬季可能不同（东北角正在施工）。

## 计算环境

STAR-CCM+ 18.02.010-R8 已装在本机（另有 15.x–19.02），并有 JDK 17。Python 用 STAR 19.02 自带的 3.10.13。本机为 Windows Server 2019，2×E5-2690 v3（24 核/48 线程），64 GB 内存，**没有调度器**。

间接证据显示本站曾用 Pawsey Setonix（Slurm，partition `work`，128 核/节点，模块 `starccm/18.02.008-R8`）。

仍未知：许可方式和余量、本人的 Pawsey 账户/分区/walltime/内存上限、STAR 默认 κ 和粗糙壁函数形式。详见 `reports/env_inventory.md`。

另外，本机另一项目的 Slurm 脚本里有明文 POD key，建议通知其所有者轮换。本项目没有复制该密钥。

## 首批建议（只建议，不执行）

| | P0 `P0_EMPTY_REL_p000_U4_Mc` | P1 `P1_BASE_REL_p000_U4_Mc` |
|---|---|---|
| 输入 | 平地、无建筑、z0=0.30 m、U10=4 m/s、δ=0、域 2136×1200×562 m、与 P1 相同的加密盒 | G0 BASE（`geometry/stl/G0_BASE.stl`），其余与 P0 相同 |
| 网格 | M_coarse，估算 ≤ 0.45–8.7 M 单元 | 同左 |
| 资源 | 本机 16–24 核；内存和耗时待试算（本机上限 64 GB） | 同左，记录峰值内存和每 100 步耗时用于校准 |
| 通过条件 | 核心区 1.5/5/10/15/80 m 处 U 漂移 ≤ 5 %、k 漂移 ≤ 10 %；质量误差 < 0.1 %；最后两个 200 步窗口差 < 0.01 U10 | 流向正确、网格质量合格、质量守恒、重算可重复 |
| 停止条件 | 不通过就停，先修剖面，**不进入 P1** | 资源超出本机就停，改为申请 Setonix |

## 等待确认

下一次实际运行的范围是：**仅在本机用 STAR-CCM+ 18.02 构建 P0 的设置文件，生成粗网格，运行 P0 一个算例。** 这一步不会自动执行。开始前需要项目负责人确认：

1. STAR-CCM+ 许可方式（UWA FLEXlm 还是 POD key）。
2. 地面粗糙壁面方案。z0=0.30 m 对应的砂粒粗糙度 ks≈2.9–5.9 m，与 1.5 m 行人高度采样冲突。可选：街区内改用铺装 z0、上游保留 0.30 m；或改用与 z0 一致的 ABL 壁函数。
3. 允许在 GUI 中用一个临时 .sim 补录宏第 8 步（边界划分、区域、粗糙壁面、探针）。这一步会占用一次许可。

可并行补充的资料：现场观察的日期、时间（+08:00）、窗户楼层和朝向；三个以上的控制点；楼高或图纸；对面沿街照片；冬季树况。
