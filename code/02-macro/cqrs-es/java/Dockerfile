# 第一阶段：用 Maven 编译打包
FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /src
COPY pom.xml .
RUN mvn -q dependency:go-offline
COPY src ./src
RUN mvn -q package -DskipTests

# 第二阶段：只带运行时
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY --from=build /src/target/cqrs-es-demo-1.0.0.jar app.jar
# 事件文件放在 /app/data，挂一个卷就能在容器重建后保留
VOLUME /app/data
ENTRYPOINT ["java", "-jar", "app.jar"]
