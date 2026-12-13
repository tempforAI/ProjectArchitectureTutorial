# 第 1 章代码：加权决策矩阵

对应正文：[第 1 章 1.6 节](../../chapters/01-methodology/README.md#16-完整实例给社区团购小程序做一次架构选型)

这是一个很小的命令行工具，把「给几个架构方案打分」这件事程序化：

1. 读入一张 CSV 表：每一行是一个质量属性（比如性能、成本），带一个权重；每一列是一个候选方案的得分
2. 算出每个方案的**加权总分**并排名
3. 给出**分数明细**，看清分数从哪里来
4. 做**敏感性分析**：单独调整每个属性的权重，看第一名会不会变。会让结论翻转的属性，就是团队最该讨论的地方

## 运行

不需要 Maven、不需要安装任何依赖。

**Python（3.10+）**

```bash
cd python
python decision_matrix.py ../community-groupbuy.csv
```

**Java（JDK 17+）**

```bash
cd java
java DecisionMatrix.java ../community-groupbuy.csv
```

**没有装 JDK 或 Python？用 Docker：**

```bash
docker run --rm -v "$PWD":/w -w /w/python python:3.12-slim python decision_matrix.py ../community-groupbuy.csv
docker run --rm -v "$PWD":/w -w /w/java eclipse-temurin:21 java DecisionMatrix.java ../community-groupbuy.csv
```

## 输出示例

```
=== 1. 加权总分排名 ===
1. 单体         85 分
2. 模块化单体    82 分
3. 微服务        61 分

=== 3. 敏感性分析：单独调整某个属性的权重，第一名会变吗？===
- 开发速度：权重=1 时第一名变成「模块化单体」
- 成本：无论权重 1~5，第一名都不变
- 可扩展性：权重=3 时第一名变成「模块化单体」；……
```

## 自己动手

复制一份 `community-groupbuy.csv`，改成你自己项目的属性、权重和方案，再运行一次。几点建议：

- 权重和分数都用 1 到 5，别用 1 到 100，精确的数字会给人「很科学」的错觉
- 让团队里**每个人先独立打分**，再把结果放在一起讨论分歧最大的格子
- 把最终的表格贴进 ADR（模板见 [templates/adr-template.md](../../templates/adr-template.md)）
