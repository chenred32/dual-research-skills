---
name: research-report
description: "用 /research-report 汇总现有深度调研数据。通用任务生成 Markdown，对文献研究生成中文综述、来源追溯和 Excel 文献对比表。"
---

定位指定项目或当前唯一匹配的 outline.yaml 与 fields.yaml。按大纲 mode 分支，缺省 general。核查缺项、过期项、孤立结果及失败项，说明实际覆盖范围。按用户要求保护已有报告版本。

## general

沿用原 Markdown 流程。扫描短指标并让用户选目录展示字段，已有选择直接采用。按当前字段结构在项目内生成并运行 generate_report.py，输出 report.md，包含锚点目录、序号、短指标与逐对象详情。按字段分组，兼容中英文分类、扁平和嵌套 JSON，优先同名字段及明确分组别名。保留 0 与 false，跳过空值、[uncertain] 和 uncertain 数组列出的字段。字典列表转为可读的分行键值，额外字段单列，列明来源和证据缺口。转义表格分隔符。不要强制学术流程或额外文件。

## academic

阅读 ../research/academic.md。按问题合并同一数据集与重复文献，先核对相互矛盾的证据。依规范写 synthesis.md、检索记录与交叉验证结论。用相邻 research/evidence.py 的 check 和 report 校验并导出，打开复核关键引用、工作表及数值。按要求可只交付一种格式。若仅有摘要或缺项，明确局限，不把草稿称为完成的系统综述。混合任务分别生成子报告，最后做带来源的决策摘要。
