# 计算环境清单（2026-12-14，只读检查）

检查方式：`scripts/env_check.ps1`（原始输出见 `reports/env_check_output.txt`）以及目录列举、`javac`/`javap` 版本查询。未启动任何求解器或商业客户端，未检出许可证，未读取环境变量的值。

## 1. 实际所在机器

| 项目 | 结果 | 来源 |
|---|---|---|
| 主机 | Windows Server 2019 Datacenter（10.0.17763）, **不是 Linux 集群登录节点** | WMI |
| CPU | 2 × Intel Xeon E5-2690 v3，24 物理核 / 48 线程 | WMI |
| 内存 | 63.9 GB | WMI |
| 项目盘 | `D:\wind_study`，D: 剩余空间运行时在 57–152 GB 间波动（共享盘） | Get-PSDrive |
| 调度器 | **无**（sbatch / qsub / bsub / HPC Pack job 均未找到）；PATH 上只有 Microsoft HPC Pack 2008 R2 的 `mpiexec` | Get-Command |
| WSL | 无 | Get-Command |
| Git | `C:\Program Files\Git`（项目目录未建 Git 仓库） | Get-Command |

## 2. 软件

| 软件 | 结果 | 备注 |
|---|---|---|
| **Simcenter STAR-CCM+** | 18.02.010-R8、19.02.013、17.06、17.02、16.04、16.02、15.06、15.02；旧版 CD-adapco 10.04、11.02、11.04 | 18.02 启动器：`C:\Program Files\Siemens\18.02.010-R8\STAR-CCM+18.02.010-R8\star\bin\starccm+.bat`。PATH 上的 `starccm+` 指向 **10.04**，调用时必须写全路径 |
| STAR-CCM+ 许可 | 存在环境变量 `CDLMD_LICENSE_FILE`（值未读取）。**是否有可用许可 / POD key：UNKNOWN** | 本轮不检出 |
| OpenFOAM | 未发现 | — |
| ANSYS Fluent | 有 `C:\Program Files\ANSYS Inc\v162` 目录，`fluent` 不在 PATH；未进一步核实 | 不作为后端 |
| Abaqus 6.14-1 | 存在 | 与本研究无关，不据此推断其他许可 |
| gmsh / ParaView | 未发现 | — |
| Python | 无系统 Python（`py` 启动器报告未安装）。使用 STAR-CCM+ 19.02 自带 **Python 3.10.13**（numpy 1.23.3、matplotlib 3.6.0、Pillow 10.0.0 不含 WebP；无 scipy/pytest） | `C:\Program Files\Siemens\19.02.013\STAR-CCM+19.02.013\star\lib\python\python.exe` |
| JDK | STAR 18.02 自带 JDK 17.0.4.1（宏的 javac 语法检查用） | `...\18.02.010-R8\jdk\win64\jdk17.0.4.1\bin\javac.exe` |

## 3. 曾用的超算（间接证据，未核实本人权限）

本机 `D:\GG HONOURS\Super computer\` 中另一个项目留有 Pawsey **Setonix** 的 Slurm 脚本和 STAR-CCM+ 18.02 宏，可以看出该站点的用法：`--partition=work`、每节点 128 核、`module load starccm/18.02.008-R8`、`-mpidriver crayex`、POD key 许可。

- 本项目的 Pawsey 项目号/账户、分区权限、配额、walltime 上限、单节点内存：**UNKNOWN**。
- 那个脚本里有**明文 POD key 和个人邮箱**。本项目没有复制它们，`jobs/` 模板要求从调用者的环境变量读取凭证。建议通知该文件的所有者轮换 POD key。

## 4. 后端选择

**STAR-CCM+ 18.02**（Java 宏），理由：
1. 本机已装 18.02，Setonix 有同一主版本的模块（18.02.008-R8）。本站已有的宏也是 18.02 写的，这是本站唯一有实际使用记录的 CFD 后端。
2. 本机和 Setonix 上都没有找到 OpenFOAM，Fluent 版本（v16.2）太旧，也没有使用记录。
3. 只开发一套实现。

需要确认：许可方式（UWA FLEXlm 还是 POD key）、STAR 18.02 粗糙壁函数的具体形式（见 `config/roughness.json` 中的 known_conflict）、k-ε 常数（STAR 默认 κ 可能是 0.42，与本项目的 0.41 不同）。
