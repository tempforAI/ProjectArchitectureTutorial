# 第一阶段：用 Maven 编译打包
FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /src
COPY pom.xml .
RUN mvn -q dependency:go-offline
COPY src ./src
RUN mvn -q package -DskipTests

# 第二阶段：同一个镜像，靠环境变量 APP_ROLE 决定启动成哪个服务
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY --from=build /src/target/event-driven-demo-1.0.0.jar app.jar
ENTRYPOINT ["java", "-jar", "app.jar"]
