package com.example.soa.xml;

import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;

import javax.xml.parsers.DocumentBuilderFactory;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

/** 最简单的 XML ⇄ Map 转换。真实的 ESB 会用 XSLT、可视化映射工具来做这件事 */
public final class XmlMessages {
    private XmlMessages() {}

    public record Parsed(String root, Map<String, Object> fields) {}

    public static String toXml(String root, Map<String, ?> fields) {
        StringBuilder sb = new StringBuilder("<").append(root).append(">");
        fields.forEach((k, v) -> sb.append("<").append(k).append(">").append(escape(String.valueOf(v)))
                .append("</").append(k).append(">"));
        return sb.append("</").append(root).append(">").toString();
    }

    public static Parsed fromXml(String xml) {
        try {
            Document doc = DocumentBuilderFactory.newInstance().newDocumentBuilder()
                    .parse(new ByteArrayInputStream(xml.getBytes(StandardCharsets.UTF_8)));
            Element root = doc.getDocumentElement();
            Map<String, Object> fields = new LinkedHashMap<>();
            NodeList children = root.getChildNodes();
            for (int i = 0; i < children.getLength(); i++) {
                Node n = children.item(i);
                if (n.getNodeType() != Node.ELEMENT_NODE) continue;
                String v = n.getTextContent();
                if ("true".equals(v) || "false".equals(v)) fields.put(n.getNodeName(), Boolean.parseBoolean(v));
                else if (v.matches("-?\\d+")) fields.put(n.getNodeName(), Integer.parseInt(v));
                else fields.put(n.getNodeName(), v);
            }
            return new Parsed(root.getNodeName(), fields);
        } catch (Exception e) {
            throw new IllegalArgumentException("XML 格式不对：" + e.getMessage(), e);
        }
    }

    private static String escape(String s) {
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;");
    }
}
