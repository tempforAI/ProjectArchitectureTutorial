# 第一阶段：用 Maven 编译打包
FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /src
COPY pom.xml .
RUN mvn -q dependency:go-offline
COPY src ./src
RUN mvn -q package -DskipTests

# 第二阶段：同一个 jar，用环境变量 ROLE 决定它扮演总线（bus）、订单系统（order）还是 ERP（erp）
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY --from=build /src/target/soa-shop-1.0.0.jar app.jar
EXPOSE 8080 8081 8082
ENTRYPOINT ["java", "-jar", "app.jar"]
