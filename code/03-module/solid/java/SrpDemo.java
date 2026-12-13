import java.util.ArrayList;
import java.util.List;

/**
 * S：单一职责原则（Single Responsibility Principle）
 * 一个类只应该有一个「被修改的理由」。
 *
 * 场景：给订单开电子发票。要算税、要排版、要存档。
 * 运行：java SrpDemo.java
 */
public class SrpDemo {

    record Line(String name, long amountCents) {
    }

    // ============ 反例：一个类管三件事 ============

    /**
     * 财务改税率、运营改发票样式、运维改存储位置，都要来改这个类。
     * 三拨人改同一个文件，改样式的人不小心动了税率，就是一次资损事故。
     */
    static class BadInvoice {
        final List<String> disk = new ArrayList<>();

        long tax(List<Line> lines) {                       // 理由 1：税务规则
            return lines.stream().mapToLong(Line::amountCents).sum() * 6 / 100;
        }

        String render(String orderId, List<Line> lines) {  // 理由 2：展示样式
            StringBuilder sb = new StringBuilder("发票 " + orderId + "\n");
            lines.forEach(l -> sb.append(l.name()).append(" ").append(l.amountCents()).append("\n"));
            return sb.append("税额 ").append(tax(lines)).toString();
        }

        void save(String orderId, List<Line> lines) {      // 理由 3：存储方式
            disk.add("/invoices/" + orderId + ".txt => " + render(orderId, lines));
        }
    }

    // ============ 正例：三个类，各管一件事 ============

    /** 只管算税。财务改规则只改这里。 */
    static class TaxCalculator {
        private final int ratePercent;

        TaxCalculator(int ratePercent) {
            this.ratePercent = ratePercent;
        }

        long tax(List<Line> lines) {
            return lines.stream().mapToLong(Line::amountCents).sum() * ratePercent / 100;
        }
    }

    /** 只管排版。想要 HTML 版发票？再写一个 Formatter 实现即可。 */
    interface InvoiceFormatter {
        String format(String orderId, List<Line> lines, long tax);
    }

    static class TextFormatter implements InvoiceFormatter {
        public String format(String orderId, List<Line> lines, long tax) {
            StringBuilder sb = new StringBuilder("发票 " + orderId + "\n");
            lines.forEach(l -> sb.append(l.name()).append(" ").append(l.amountCents()).append("\n"));
            return sb.append("税额 ").append(tax).toString();
        }
    }

    static class HtmlFormatter implements InvoiceFormatter {
        public String format(String orderId, List<Line> lines, long tax) {
            return "<h1>发票 " + orderId + "</h1><p>共 " + lines.size() + " 项，税额 " + tax + " 分</p>";
        }
    }

    /** 只管存。 */
    static class InvoiceArchive {
        final List<String> stored = new ArrayList<>();

        void store(String orderId, String content) {
            stored.add(orderId + " => " + content);
        }
    }

    /** 把三件事串起来的「流程」。它本身也只有一个理由被修改：开票流程变了。 */
    static class InvoiceService {
        private final TaxCalculator tax;
        private final InvoiceFormatter formatter;
        private final InvoiceArchive archive;

        InvoiceService(TaxCalculator tax, InvoiceFormatter formatter, InvoiceArchive archive) {
            this.tax = tax;
            this.formatter = formatter;
            this.archive = archive;
        }

        String issue(String orderId, List<Line> lines) {
            String content = formatter.format(orderId, lines, tax.tax(lines));
            archive.store(orderId, content);
            return content;
        }
    }

    // ============ 演示 ============
    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError("❌ " + what);
        System.out.println("  ✅ " + what);
    }

    public static void main(String[] args) {
        List<Line> lines = List.of(new Line("苹果", 2000), new Line("牛奶", 1200));

        System.out.println("反例：算税、排版、存档挤在一个类里");
        BadInvoice bad = new BadInvoice();
        bad.save("O1", lines);
        System.out.println("  " + bad.disk.get(0).replace("\n", " | "));
        System.out.println("  想把发票改成 HTML？只能改 BadInvoice.render，而它和算税、存档在同一个文件里。");

        System.out.println();
        System.out.println("正例：税率、样式、存储各自独立变化");
        TaxCalculator tax = new TaxCalculator(6);
        check(tax.tax(lines) == 192, "单独测算税：3200 分 × 6% = 192 分");
        InvoiceArchive archive = new InvoiceArchive();
        String text = new InvoiceService(tax, new TextFormatter(), archive).issue("O1", lines);
        String html = new InvoiceService(tax, new HtmlFormatter(), archive).issue("O2", lines);
        check(text.contains("税额 192") && html.startsWith("<h1>"), "换 HTML 样式只是换一个 Formatter，算税代码没动");
        check(archive.stored.size() == 2, "两张发票都已存档");
    }
}
