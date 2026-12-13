package com.example.layered;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.Architectures.layeredArchitecture;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

/**
 * 用 ArchUnit 把「分层规则」写成测试：谁违反了规则，mvn test 就会失败，代码合不进主干。
 * 光靠口头约定，半年后分层一定会被破坏；变成测试，规则才能长久地守住。
 */
@AnalyzeClasses(packages = "com.example.layered", importOptions = ImportOption.DoNotIncludeTests.class)
class LayeredArchitectureTest {

    /** 严格的上下依赖关系：上层可以调下层，下层绝不能反过来调上层，表现层也不能跳过业务层直接查数据 */
    @ArchTest
    static final ArchRule layers = layeredArchitecture().consideringOnlyDependenciesInLayers()
            .layer("Controller").definedBy("..controller..")
            .layer("Service").definedBy("..service..")
            .layer("Repository").definedBy("..repository..")
            .layer("Domain").definedBy("..domain..")
            .whereLayer("Controller").mayNotBeAccessedByAnyLayer()
            .whereLayer("Service").mayOnlyBeAccessedByLayers("Controller")
            .whereLayer("Repository").mayOnlyBeAccessedByLayers("Service")
            .whereLayer("Domain").mayOnlyBeAccessedByLayers("Controller", "Service", "Repository");

    /** 业务层不应该知道 HTTP 的存在 */
    @ArchTest
    static final ArchRule serviceKnowsNothingAboutWeb = noClasses().that().resideInAPackage("..service..")
            .should().dependOnClassesThat().resideInAnyPackage("org.springframework.web..", "org.springframework.http..");
}
