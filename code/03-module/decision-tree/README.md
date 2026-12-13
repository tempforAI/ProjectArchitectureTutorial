# 3.7 模块级决策树：一个可以交互的选型脚本

配套正文：[chapters/03-module/07-decision-tree.md](../../../chapters/03-module/07-decision-tree.md)

拿到一个模块级的设计问题（分支越来越多、状态乱了、规则被绕过、不知道代码放哪层……），回答几道选择题，脚本告诉你：

- 建议用什么做法
- 为什么
- 代价是什么
- 别过头：用过头的样子
- 去哪一节看讲解，去哪个目录看代码

## 目录

```
decision-tree.txt   决策树本身：10 个问题、23 个结论，纯文本
scenarios.txt       23 个典型场景（答案 => 期望结论），两种语言的测试共用
java/DecisionTree.java   单文件，JDK 17+ 直接运行，不需要 Maven
python/decide.py         只用标准库
python/test_decide.py    pytest
```

**决策树不写在代码里**。两个脚本读同一份 `decision-tree.txt`，改树只改文本文件，Java 和 Python 同时生效。这就是 3.4 节「查表代替分支」：把会变的部分做成数据。

## Python

```bash
cd python
python decide.py                  # 交互式：输入序号，b 返回上一步，q 退出
python decide.py --answers 1,2,1  # 直接给答案
python decide.py --list           # 列出所有结论和路径
python decide.py --check          # 检查树的结构

pip install -r requirements.txt
pytest -q                         # 29 passed
```

## Java

```bash
cd java
java DecisionTree.java                  # 交互式
java DecisionTree.java --answers 1,2,1
java DecisionTree.java --list
java DecisionTree.java --check
java DecisionTree.java --self-test      # 用 ../scenarios.txt 自测
```

Windows 或中文显示乱码时，先设置 UTF-8：Linux/macOS 用 `export LANG=C.UTF-8`，Windows 用 `chcp 65001`。

## 预期输出

```
$ python decide.py --check
结构正常：10 个问题，23 个结论，23 条路径

$ python decide.py --answers 1,2,1
你的回答：
  你现在碰到的是哪一类问题？
    → 一段 if-else 或 switch 越写越长
  分支现在有几种？还会继续增加吗？
    → 4 种以上，或者隔一两个月就要加一种
  这些分支之间是什么关系？
    → 互相替换，每次只走其中一个（支付方式、配送方式）

建议：策略模式 + 注册表
  为什么：每种分支一个类，新增一种只加一个类，不改旧代码，可以单独测试。
  代价：类变多，读代码时要跳到具体实现里看。
  别过头：只有两三种时不要用；策略之间如果需要组合，那是装饰器或责任链。
  参考：3.3 节策略模式，3.4 节从 if-else 重构到策略的全过程
  代码：code/03-module/when-patterns

$ java DecisionTree.java --self-test
✅ 自测通过：26 项
```

`--list` 的输出就是整棵树的「答案速查表」：

```
1,1      if-else 就够了
1,2,1    策略模式 + 注册表
1,2,2    责任链
1,2,3    装饰器模式
1,2,4    模板方法
1,2,5    工厂
2,1      一个枚举字段加几个判断
2,2      状态机（一张流转表）
3,1      按变化原因拆分（高内聚、单一职责）
3,2      通过接口或事件交互，数据各管各的
3,3      依赖倒置：依赖接口，由外部注入实现
4,1      贫血模型 + 薄 Service
4,2,1    DDD 聚合 + 值对象 + 领域事件
4,2,2    充血模型，但不必全套 DDD
5,1      适配器
5,2      适配器 + 策略（或工厂）
6,1      在同一个应用服务、同一个事务里直接调用
6,2      观察者 / 领域事件，事务提交后发布
6,3      本地消息表（Outbox）+ 消息队列
7,1      web 层（Controller、DTO、异常处理）
7,2      应用服务
7,3      领域对象（实体、值对象）
7,4      基础设施层（仓储实现、外部客户端）
```

## 自己动手

1. 在 `decision-tree.txt` 里给 `[branch_kind]` 加一个选项「分支要按优先级依次尝试，第一个能处理的就处理」，指向一个新结论（提示：还是责任链，只是「找到就停」）。跑 `--check` 和测试，看哪个测试提醒你补典型场景。
2. 故意把某个选项的目标写错，跑 `--check`，看报错信息。
3. 用你们项目里最近一次「设计讨论」走一遍这棵树，结论和当时的决定一样吗？不一样的话，是树漏了问题，还是当时的决定有问题？
