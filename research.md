---
name: research
description: "启动深度调研、技术对标、选型、研究现状分析与文献综述。使用 /research 或自然语言提出主题，自动区分通用和学术任务，生成可续研大纲。"
---

# 研究立项

识别 /research [--mode academic|general] 主题。用户明确要求从调研到报告时，在约定范围内继续执行 research-deep 和 research-report。仅要求大纲时到大纲为止。五个技能安装在同一父目录，用相邻目录中的 SKILL.md 进入下一阶段。

## 先看问题要用什么证据回答

1. 优先遵从用户指定模式、来源范围、交付物及时间范围。已有项目继承 outline.yaml 的 mode，旧项目缺省 general。仅在用户要求时迁移，另存一份大纲并隔离结果。无效模式要提示修正。
2. 新项目需要原始论文、系统综述、实验或模拟结果、机理、试验方法、模型验证、参数可比性时用 academic。即使没有“论文”两字也可选此模式。
3. 厂商、价格、市场、政策、选型、行业动态、产品功能及科研管理调研用 general。研究机构采购设备、学术软件定价仍属通用。不要因出现“科研”或专业名词就切到学术模式。
4. 混合任务拆成两个子目录，各自保留两份 YAML 和独立结果，最后只在总报告汇总。文献评估与供应商承诺分栏。模糊时根据主要交付物说明假设，只有选择会明显改变工作且无法判断时才询问。
5. 记录 mode 和一句 mode_reason。下游阶段直接继承。仅 academic 读取同目录 academic.md，应用检索、证据与输出规范。

## 起草与校对

- 先列调研对象和分组字段，邀请用户增删，确认时间范围、既有字段文件和并行批次设置。已给出的约束直接采用。可将问题合并，用户允许自主推进时说明默认值。
- 用可用的 web_researcher 或直接联网，按主题、当天日期、时间段、初始对象及字段查漏补缺。返回新增对象与理由、新字段及理由、来源链接。学术模式同步记录检索日志。仅使用授权来源。
- 合并并去重，在工作目录使用安全的主题短名创建项目，不覆盖旧项目。持久化示例结构如下，内容须替换成真实任务。id 唯一稳定，仅用小写英数字、下划线和连字符。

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

字段名跨组唯一。无 required 标记时全部必填，有标记时只强制 required 为 true 的字段。保留旧 field_categories 格式。展示大纲、假设、项目路径和后续入口，按约定确认后执行。
