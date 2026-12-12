# Dual Research Skills

面向 Codex 的五个深度调研技能。按问题需要的证据选择流程，支持增量补查、断点续研和中文学术综述。

| 你要解决的问题 | 采用的流程 | 默认交付物 |
| --- | --- | --- |
| 采购设备、比较厂商服务、跟踪政策与行业动态 | general 通用 | Markdown 调研报告 |
| 综述论文、核对试验参数、比较模型与实测结果 | academic 学术 | 中文 Markdown 综述和 Excel 文献对比表 |
| 同时核对实验结果与供应商报价 | 拆成两个子项目 | 两份子报告与决策摘要 |

## 从源码生成技能

仓库根目录存放五个可直接审阅的 Markdown 源文件。下载源码并解压，或克隆仓库。进入项目根目录后运行下列命令。安装脚本只用 Python 标准库，建议 Python 3.10 及以上。

```sh
python install.py
```

默认在 dist/skills 生成五个标准技能目录，每个目录含 SKILL.md。可直接让支持读取文件的助手从 dist/skills/research/SKILL.md 开始执行。若要更新现有 Codex 技能，可指定目标目录。Windows PowerShell 示例为

```powershell
python .\install.py --target "$HOME\.codex\skills"
```

macOS 或 Linux 可运行 `python install.py --target "$HOME/.codex/skills"`。自定义技能路径请换成实际目录。只更新清单中的八个文件。若已有同名文件，先在目标目录的上一级生成带时间戳的 research-backup 备份。重复运行会跳过相同内容。恢复时将下例中的 BACKUP_PATH 换成实际备份目录。

```powershell
python .\install.py --target "$HOME\.codex\skills" --restore "BACKUP_PATH"
```

恢复仅覆盖已备份的文件，保留新增文件。脚本不改 PATH、Python 环境、Work 加载方式、模型或 MCP 配置。实际自动发现和命令支持取决于宿主。

## 五个入口

| 入口与源码 | 用途 |
| --- | --- |
| [research](research.md) | 确定模式、范围与对象，生成 outline.yaml 和 fields.yaml |
| [research-add-items](research-add-items.md) | 去重后增补对象，保留已有记录 |
| [research-add-fields](research-add-fields.md) | 增补字段并标出需补查的结果 |
| [research-deep](research-deep.md) | 分批查证与校验，支持按对象续研 |
| [research-report](research-report.md) | 按模式汇总和导出 |

在支持技能的客户端用自然语言指定技能，或按其支持的命令格式调用。例如

```text
/research 比较高校实验室仪器的采购价格与售后条款
/research --mode academic 综述太阳能集热器试验与数值预测偏差，给出原文定位
/research-add-items 增加近三年发表的独立验证研究
/research-add-fields 增加测量不确定度、适用范围和试验规模
/research-deep
/research-report
```

可以一次要求完成全流程。未指定模式时由助手阅读研究目标判断。旧大纲无 mode 时沿用 general。通用模式保留两种字段结构、英文结果值、批次确认、可选目录字段和跳过不确定值的规则。既有项目迁移前保留原始结果。

## 学术模式的证据要求

[学术流程与数据示例](academic.md)说明如何在当前助手内使用可用的 Zotero、Google Scholar 和 ScanSci-PDF 接口。工具按宿主提供的权限调用，离线脚本只处理结果。检索受限时记录失败与替代渠道。默认只读 Zotero，写回须有用户指示。

每条证据关联文献、页码或章节、图表、单位和条件。保留无 DOI 说明，区分实验、仿真、综述转引和推断。按原始数据集统计独立支持，出现矛盾时显示冲突。重复版本和数据集需要研究者复核。脚本能发现结构错误，无法验证原文真伪或替代学术判断。

Excel 含文献对比、证据明细、交叉验证、研究字段、检索日志、待核实六张表。报告正文由助手撰写，脚本对照来源编号并附加明细。仅需 Markdown 时可用 --only md。

## 校验与测试

字段校验及学术脚本需要 PyYAML，Excel 导出和测试另需 openpyxl。使用已有的相应 Python 环境。以下命令在仓库根目录执行，PROJECT 指向实际研究项目，数据格式见上方学术流程。

```sh
python -m unittest -v test_research
python validate_json.py -f PROJECT/fields.yaml -d PROJECT/results
python evidence.py check PROJECT
python evidence.py report PROJECT --out review-01
```

第一条使用合成数据，无需联网。第二条用于通用结果，后两条用于学术项目。请将研究数据放在独立目录，不要把私有论文、配置、凭据或检索日志提交到公开仓库。
