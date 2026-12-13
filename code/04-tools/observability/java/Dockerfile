# 第一阶段：用 Maven 编译打包
FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /src
COPY pom.xml .
RUN mvn -q dependency:go-offline
COPY src ./src
RUN mvn -q package -DskipTests

# 第二阶段：只带上 jar（多阶段构建的细节见 4.9 节）
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY --from=build /src/target/order-observability.jar app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=75", "-jar", "app.jar"]
