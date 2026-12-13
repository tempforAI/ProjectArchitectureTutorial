package com.example.shop;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.base.DescribedPredicate.alwaysTrue;
import static com.tngtech.archunit.core.domain.JavaClass.Predicates.resideInAPackage;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static com.tngtech.archunit.library.Architectures.onionArchitecture;

/**
 * 用 ArchUnit 把六边形架构的规矩写成测试：
 *   1. 依赖只能从外往里：适配器 → 应用层（端口）→ 领域；领域不依赖任何人；
 *   2. 适配器之间互不依赖（Web 适配器不能直接调数据库适配器）；
 *   3. 业务核心（domain + application）不能出现 Spring、JDBC。
 */
@AnalyzeClasses(packages = "com.example.shop", importOptions = ImportOption.DoNotIncludeTests.class)
class HexagonalArchitectureTest {

    @ArchTest
    static final ArchRule 依赖只能从外往里 = onionArchitecture()
            .domainModels("..domain..")
            .applicationServices("..application..")
            .adapter("web", "..adapter.in.web..")
            .adapter("memory", "..adapter.out.memory..")
            .adapter("jdbc", "..adapter.out.jdbc..")
            .adapter("sms", "..adapter.out.sms..")
            .withOptionalLayers(true)
            // config 是组装根：唯一允许同时认识端口和所有适配器的地方
            .ignoreDependency(resideInAPackage("..config.."), alwaysTrue());

    @ArchTest
    static final ArchRule 业务核心不依赖框架 = noClasses()
            .that().resideInAnyPackage("..domain..", "..application..")
            .should().dependOnClassesThat().resideInAnyPackage("org.springframework..", "java.sql..", "javax.sql..",
                    "jakarta..");
}
