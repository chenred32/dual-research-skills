---
name: research
description: "针对多来源技术对标、研究现状、系统选型、学术综述和既有调研续研进行证据综合，支持 /research。简单事实、常规选型、单篇论文解读和只写研究提示词无需完整流程。"
---

# 研究立项

识别 /research [--mode academic|general] 主题。要求完整研究、综述或报告时，在约定范围内继续执行 research-deep 和 research-report。仅要求大纲时到大纲为止。各阶段共用同一入口，按需读同目录文件。

## 先看问题要用什么证据回答

1. 优先遵从用户指定模式、来源范围、交付物及时间范围。已有项目继承 outline.yaml 的 mode，旧项目缺省 general。仅在用户要求时迁移，另存一份大纲并隔离结果。无效模式要提示修正。
2. 新项目需要原始论文、系统综述、实验或模拟结果、机理、试验方法、模型验证、参数可比性时用 academic。即使没有“论文”两字也可选此模式。
3. 厂商、价格、市场、政策、选型、行业动态、产品功能及科研管理调研用 general。研究机构采购设备、学术软件定价仍属通用。不要因出现“科研”或专业名词就切到学术模式。
4. 复杂、长期且需要续研的混合任务按模式分目录。一次性任务在同一交付中分开说明证据类型。文献评估与供应商承诺分栏。模糊时根据主要交付物说明假设，只有选择会明显改变工作且无法判断时才询问。
5. 记录 mode 和一句 mode_reason。下游阶段直接继承。仅 academic 读取同目录 academic.md，应用检索、证据与输出规范。

## 起草与校对

- 直接采用已明确的范围、时间、字段和格式。根据研究目的选择可复核的默认值并说明假设。仅在关键决策缺失时合并询问。批次和执行顺序自行安排，按授权使用代理。
- 需要外部查证时，按授权直接联网或委托可用的研究助手，补查实际证据缺口。返回新增对象与理由、新字段及理由、来源链接。学术模式同步记录检索日志。仅使用授权来源。
- 合并去重。仅在需要续研、结构化校验或指定项目交付时，使用安全的主题短名创建项目，不覆盖旧项目。持久化示例结构如下，内容须替换成真实任务。id 唯一稳定，仅用小写英数字、下划线和连字符。

outline.yaml

```yaml
topic: 设备选型
mode: general
mode_reason: 对比在售产品及服务
time_range: 当前
items:
  - id: item-01
    name: 候选设备
    category: 设备
    description: 核对可用规格和条件
execution:
  batch_size: 3
  items_per_agent: 1
  output_dir: results
```

fields.yaml

```yaml
fields:
  basic_info:
    - {name: model, description: 型号, detail_level: brief}
    - {name: specifications, description: 规格及适用条件, detail_level: detailed}
  technical_features:
    - {name: limitations, description: 限制, detail_level: moderate}
uncertain: []
```

字段名跨组唯一。无 required 标记时全部必填，有标记时只强制 required 为 true 的字段。保留旧 field_categories 格式。展示大纲、假设、项目路径和后续入口，只有用户要求先审大纲时才等待。

## 从统一入口调研或续研

版本 2.1.0 · [源码与校验清单](https://github.com/chenred32/dual-research-skills)。

用户使用本技能提出深度调研任务时，按研究目的选择模式。用户已给出范围、时间和交付物时，直接推进。针对简短答疑只需按目标查证，无需创建完整项目目录。

| 用户意图 | 在本技能目录读取 |
| --- | --- |
| 补充调研对象或文献 | research-add-items.md |
| 补充比较维度或提取字段 | research-add-fields.md |
| 执行深度调研或续研 | research-deep.md |
| 汇总中文综述、通用报告或导出 Excel | research-report.md |
| 执行任一学术阶段 | academic.md |

定时任务和一次性答复按交付要求选择步骤，不强制建立项目目录或另存附件。已核对且未变化的规范与证据直接复用。这些文件的工作流由本技能直接执行。脚本都位于本技能目录。仅在需要时核对工具和执行条件。无法执行本地脚本时，按规范核查原文并用可用的文档或表格工具生成所需交付物。定时任务使用其已确认的范围、格式、检索与证据要求，直接推进各阶段。

## 本地脚本

若用户或项目已指定解释器，遵从该选择。否则交互任务与定时任务均优先用用户主目录下的 research 虚拟环境。Windows PowerShell 可执行以下命令选定解释器，再将工作流中的 RESEARCH_PYTHON 替换成 & $ResearchPython。将 RESEARCH 换为受信任的本技能目录，保留路径引号。其他系统使用 ~/.venvs/research/bin/python 或已核验的环境。

```powershell
$ResearchPython = Join-Path $HOME '.venvs\research\Scripts\python.exe'
```

需要字段校验时使用 PyYAML，生成 Excel 另需 openpyxl。指定环境缺失时按授权改用已有的兼容环境，或说明未跑的校验和替代核查结果。避免误用办公软件自带解释器。无需改 PATH、全局安装依赖或每次激活环境。无本机文件访问能力的宿主按现有能力交付，不能把手工核对说成脚本已执行。
