# Dual Research Skills 2.2.0

用一个 research 入口完成通用调研和学术调研。按问题需要的证据选择模式，支持补充对象、增补字段、断点续研和中文报告。

| 目标 | 模式 | 常见交付 |
| --- | --- | --- |
| 比较产品、供应商、市场或政策 | general | 带来源的 Markdown 报告 |
| 核对实验参数、模型、机理或原始论文 | academic | 中文综述和 Excel 文献对比 |
| 混合任务 | 按证据类型分别处理 | 区分实测结果与供应商主张，按需分项目 |

## 从源码安装

使用 Python 3.10 或更新版本，在仓库根目录运行以下命令。安装器和版本检查仅用标准库。字段校验和 Excel 导出的依赖版本记录在 [requirements.txt](requirements.txt)。

```sh
python install.py
python verify_release.py dist/skills/research
```

默认生成一个包含九个文件的目录。宿主从其中的 SKILL.md 进入，按需读取阶段说明。实际加载和斜杠命令支持取决于宿主。需要覆盖已有安装时，先比较并保留本地定制。目标应指向 research 的父目录。

```powershell
python .\install.py --target "$HOME\.codex\skills"
python .\verify_release.py "$HOME\.codex\skills\research"
```

再次运行会跳过内容相同的文件。安装器会在目标目录的上一级备份被覆盖的文件。以下命令只恢复备份内的原件，保留新增文件。请替换 BACKUP_PATH 为真实备份路径。

```powershell
python .\install.py --target "$HOME\.codex\skills" --restore "BACKUP_PATH"
```

从 1.x 迁移时，旧的四个独立阶段目录不会被删除或重新安装。若有重复触发，先核实旧目录的用途，再按宿主支持的方式停用旧入口。原有项目、字段和执行授权继续适用。手工修改过的文件需先合并再更新。

## 使用

```text
/research --mode academic 对比实验测量与数值模拟的不确定度
/research --mode academic --depth exhaustive 追溯测量方法的原始依据、独立复现与失败工况
/research --mode general --depth quick 快速筛查三种设备的适用条件
/research --mode general 对比三种测量设备的选型条件
/research 在现有项目中增加两篇论文，只补查缺少的实验条件
```

[研究入口](research.md)按需调用[增补对象](research-add-items.md)、[增补字段](research-add-fields.md)、[执行与续研](research-deep.md)、[汇总与导出](research-report.md)。仅要求大纲或一次性答复时遵守交付范围，无需建立完整项目。

[学术模式](academic.md)记录来源、阅读范围、条件、单位和页码或章节。区分实验、模拟、综述转引和推断，按原始数据集复核独立支持。检索和写回权限由宿主及用户授权决定。脚本只在本地校验已有数据，不会自动下载论文或修改文献库。报告含证据明细和交叉验证，程序不能验证原文真伪。

### 2.2 版的多轮检索

完整调研默认按子问题分别推进。每轮先阅读结果，再据此调整下一轮的问题和来源。并行查询只算同一轮。下表是每条线的默认安排，用户给定的范围与预算优先。

| 深度 | 计划有效轮次 | 尝试上限 | 检索重点 |
| --- | ---: | ---: | --- |
| quick | 1 | 2 | 快速定位并核对核心来源 |
| deep | 4 | 7 | 初查、追溯原件、寻找反例、复核 |
| exhaustive | 6 | 10 | 在 deep 基础上扩展检索路径，专门处理冲突与边界 |

仍有关键缺口时按线定向补查。进入补查后，最近两轮有效检索都无新增时停止该线，报告局限。仅失败或重复的请求耗用尝试预算，不推进阶段。系统综述按预定方案执行。

一次性任务可直接在会话中完成。需要续研时，按[大纲示例](research.md)设置 `execution.search.tracks`，按[轮次记录说明](research-deep.md)填写 search.json。在检索前及每轮结束后执行 `python rounds.py PROJECT` 查看下一步。脚本无需论文结果文件，仅读取本地日志。网络检索由宿主助手按授权执行。旧项目不启用计划时可继续校验或导出。

子问题分工、原始来源核查和独立复核的设计参考了 [Gemini DemoLab deep-research](https://github.com/google-gemini/demolab/blob/main/skills/deep-research/SKILL.md)。本项目自行设计了分阶段检索、逐轮复盘、停查条件和续研脚本。

### 学术交叉验证

在撰写综述前，可运行 `python evidence.py check PROJECT --claims` 查看 JSON 格式的分组结果。此命令只读，无需先写 synthesis.md。导出报告时自动执行相同核查。

例如，三篇论文都支持同一命题。前两篇复用同一组实验数据，第三篇采用数值模拟。交叉验证表将列出实验、模拟各一行，每行有一组支持。若另有一篇摘要提出反例，报告列出其来源并提示补查全文。只有同组的直接支持与直接反证同时出现，才标为“存在冲突”。

- 同一命题按证据类型、条件、单位和定性或定量分行。保留原来六张工作表及各表原有列顺序，新增列排在右侧。读取结果的脚本应按组处理，不能假设每个命题只有一行或跨行累加独立支持数。
- 来源可增填 `publication_status`。旧记录缺省时显示“未标注”，沿用原有候选资格。新项目应明确标注，预印本和发表状态不明的材料仅作线索。
- 按 [学术规范](academic.md) 核对 DOI、版本、数据来源及可比条件。脚本不会自动换算单位、辨认同义工况、查询撤稿或判断数值是否一致。

## 运行与版本核对

建议使用独立环境。以下 PowerShell 示例适用于已选定可信 Python 且目标环境尚未创建的情况。已有环境请先检查依赖，避免覆盖。

```powershell
python -m venv "$HOME\.venvs\research"
$ResearchPython = Join-Path $HOME '.venvs\research\Scripts\python.exe'
& $ResearchPython -m pip install -r requirements.txt
& $ResearchPython -m unittest discover -v
& $ResearchPython validate_json.py -f PROJECT/fields.yaml -d PROJECT/results
& $ResearchPython evidence.py report PROJECT --out review-01
```

把 PROJECT 替换成项目路径。最后两条分别用于通用和学术项目。测试仅用合成数据。导出时检查六张工作表和 Markdown 来源标识。已有报告不会被覆盖。

[release.json](release.json)按安装后的文件名记录 UTF-8 文本的 SHA-256，忽略 BOM 和 CRLF 与 LF 的差异。核对时使用同一提交的源码与清单，按实际文件逐项比较。校验器报告缺失或变化的受管文件，保留额外的本地文件。不同宿主的安装需分别核实，不可读的文件标为未验证。不要把私有研究数据、个人路径、凭据或内部任务内容提交到公开仓库。
