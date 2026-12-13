package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

/**
 * 模块边界的「自动守门员」。
 * verify() 会检查：
 *   1. 模块之间没有循环依赖；
 *   2. 一个模块只使用了别的模块根包里的「公开」类型，没有碰别人 internal 子包里的东西。
 * 有人违反了规则，mvn test 就失败，代码合不进主干。
 */
class ModularityTest {
    static final ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

    @Test
    void 模块边界没有被破坏() {
        modules.forEach(System.out::println);   // 打印每个模块、它的公开类型和依赖，方便你看清结构
        modules.verify();
    }

    @Test
    void 生成模块文档() {
        // 在 target/spring-modulith-docs 下生成 PlantUML 模块关系图和每个模块的说明（Module Canvas）
        new Documenter(modules).writeDocumentation();
    }
}
