"""Router 覆盖差距分析工具�?

对比 Excel 分类知识库（``题目分类规则`` / ``路由增强`` 两个 sheet）与项目的路�?
分类器（``math_agent.knowledge.capabilities.router_taxonomy``），量化知识库的 179 个小类能�?router �?
subject 关键�?/ patterns 命中多少，找�?router 覆盖不到的差距并生成报告�?

模块划分�?

* ``loader``   —�?读取 xlsx、解析触发关键词、按小类代码合并、加�?router 规格�?
* ``analyzer`` —�?匹配算法与差距计算，返回结构化的 ``CoverageReport``�?
* ``report``   —�?渲染 Markdown �?JSON�?
* ``cli``      —�?argparse 入口，组装流程�?

直接运行�?

    python -m tools.router_coverage <xlsx1> [xlsx2 ...] \
        [--markdown PATH] [--json PATH] [--threshold FLOAT] [--router MODULE]
"""

