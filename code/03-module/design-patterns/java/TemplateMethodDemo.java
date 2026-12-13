import java.util.ArrayList;
import java.util.List;

/**
 * 模板方法（Template Method）：不同报表导出
 *
 * 痛点：销售日报导出 CSV、库存报表导出 Markdown、对账单导出……每种报表都要
 *       「查数据 → 过滤 → 写表头 → 逐行写 → 写汇总」，步骤一模一样，只有个别步骤不同。
 *       复制粘贴五份，修一个 bug 要改五处，还总有一处忘改。
 * 做法：父类把「流程骨架」写死在一个 final 方法里，子类只填其中几个「空」。
 *
 * 运行：java TemplateMethodDemo.java
 */
public class TemplateMethodDemo {

    record Row(String sku, String name, long value) {
    }

    /** 父类：定义导出流程（模板），并提供一个可选的「钩子」 */
    static abstract class ReportExporter {

        /** 模板方法：final，子类不能改流程顺序 */
        public final String export() {
            List<Row> rows = new ArrayList<>(fetchRows());
            rows.removeIf(r -> !include(r));            // 钩子：默认全部保留
            StringBuilder out = new StringBuilder();
            out.append(header()).append("\n");
            for (Row r : rows) {
                out.append(formatRow(r)).append("\n");
            }
            out.append(footer(rows));
            return out.toString();
        }

        protected abstract List<Row> fetchRows();      // 必填：数据从哪来

        protected abstract String header();            // 必填：表头

        protected abstract String formatRow(Row r);    // 必填：每一行怎么写

        /** 钩子（hook）：子类可以覆盖，也可以不管 */
        protected boolean include(Row r) {
            return true;
        }

        protected String footer(List<Row> rows) {
            return "共 " + rows.size() + " 行";
        }
    }

    /** 销售日报：CSV 格式 */
    static class SalesCsvReport extends ReportExporter {
        protected List<Row> fetchRows() {
            return List.of(new Row("SKU-1", "苹果", 12800), new Row("SKU-2", "牛奶", 0), new Row("SKU-3", "面包", 4500));
        }

        protected String header() {
            return "sku,name,sales_cents";
        }

        protected String formatRow(Row r) {
            return r.sku() + "," + r.name() + "," + r.value();
        }

        @Override
        protected boolean include(Row r) {             // 只导出有销量的
            return r.value() > 0;
        }

        @Override
        protected String footer(List<Row> rows) {
            return "total," + rows.stream().mapToLong(Row::value).sum();
        }
    }

    /** 库存预警：Markdown 表格，用默认的钩子和汇总 */
    static class LowStockMarkdownReport extends ReportExporter {
        protected List<Row> fetchRows() {
            return List.of(new Row("SKU-2", "牛奶", 3), new Row("SKU-9", "鸡蛋", 1));
        }

        protected String header() {
            return "| SKU | 商品 | 剩余库存 |\n| --- | --- | --- |";
        }

        protected String formatRow(Row r) {
            return "| " + r.sku() + " | " + r.name() + " | " + r.value() + " |";
        }
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError("❌ " + what);
        System.out.println("  ✅ " + what);
    }

    public static void main(String[] args) {
        String csv = new SalesCsvReport().export();
        String md = new LowStockMarkdownReport().export();
        System.out.println(csv.indent(4));
        System.out.println(md.indent(4));
        check(!csv.contains("牛奶") && csv.endsWith("total,17300"), "销售日报用钩子过滤掉了零销量，并自定义了汇总行");
        check(md.endsWith("共 2 行"), "库存报表直接用父类默认的汇总行");
        System.out.println("  新增一种「对账单」报表？写一个子类，填三个方法即可，流程不会被写错。");
    }
}
