---
name: research-add-fields
description: "用 /research-add-fields 给已有调研增加比较维度、字段定义或学术证据要求，识别需要补查的结果。"
---

定位指定或当前项目的 fields.yaml 和 outline.yaml，存在多个项目时先消除歧义。继承 mode，缺省 general。

1. 收集用户字段，按需联网补充常用比较维度。展示名称、分组、定义、detail_level（brief、moderate、detailed）、单位和必填性。拒绝重名及 uncertain 等保留名。学术项目先读 ../research/academic.md，保留证据结构，将新增维度写入每个结果的 data。
2. 明确确认后按原格式增量更新 fields.yaml。若首次使用 required 标记，显式写回已有字段的原必填性，避免原必填项变为可选。保留旧数据及结果文件。
3. 列出受影响对象和缺失字段。下轮 research-deep 只补查缺项并重新校验，不能据文件存在跳过。
