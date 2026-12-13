# 第一阶段：用 Maven 编译打包
FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /src
COPY pom.xml .
RUN mvn -q dependency:go-offline
COPY src ./src
RUN mvn -q package -DskipTests

# 第二阶段：只带上打好的 jar。六边形架构仍然是一个单体，部署单元还是这一个 jar
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY --from=build /src/target/hexagonal-shop-1.0.0.jar app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "app.jar"]
