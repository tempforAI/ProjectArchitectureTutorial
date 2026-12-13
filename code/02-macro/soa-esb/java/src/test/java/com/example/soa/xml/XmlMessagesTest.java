package com.example.soa.xml;

import org.junit.jupiter.api.Test;

import java.util.LinkedHashMap;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;

/** 总线的核心本事之一：JSON（Map）⇄ XML 互相翻译 */
class XmlMessagesTest {
    @Test
    void Map转XML() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("productId", 1);
        m.put("quantity", 2);
        assertEquals("<reserve><productId>1</productId><quantity>2</quantity></reserve>",
                XmlMessages.toXml("reserve", m));
    }

    @Test
    void XML转Map_自动识别布尔和数字() {
        XmlMessages.Parsed p = XmlMessages.fromXml("<r><ok>true</ok><left>8</left><name>键盘</name></r>");
        assertEquals("r", p.root());
        assertEquals(Map.of("ok", true, "left", 8, "name", "键盘"), p.fields());
    }
}
