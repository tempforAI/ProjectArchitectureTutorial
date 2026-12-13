# syntax=docker/dockerfile:1
# ============================================================
# 商品服务（Java 版）的多阶段构建
#
# 为什么分两个阶段？
#   编译需要 JDK + Maven + 几百 MB 的依赖缓存，运行只需要 JRE + 一个 jar。
#   如果一个阶段搞定，这些编译工具会全部留在最终镜像里，镜像又大又不安全。
#   多阶段构建：第一阶段编译，第二阶段只把产物拷过去，编译工具留在第一阶段丢掉。
# ============================================================

# ---------- 第一阶段：编译 ----------
FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /src

# 先只拷 pom.xml 下载依赖。Docker 是按层缓存的：
# 只要 pom.xml 没变，下面这一层就直接用缓存，改业务代码重新构建不用再下一遍依赖。
COPY pom.xml .
RUN mvn -q dependency:go-offline

# 再拷源码编译。源码经常变，所以放在依赖之后。
COPY src ./src
RUN mvn -q package -DskipTests \
    # 把 fat jar 拆成「依赖层」和「业务代码层」，下一阶段分开拷贝，
    # 这样只改了业务代码时，推送镜像只需要推最上面那一小层
    && java -Djarmode=tools -jar target/product-service.jar extract --layers --launcher --destination target/extracted

# ---------- 第二阶段：运行 ----------
FROM eclipse-temurin:17-jre
WORKDIR /app

# 不用 root 跑：万一应用被攻破，攻击者拿到的也只是一个普通用户
RUN groupadd --system app && useradd --system --gid app --no-create-home app

# 按「最不常变 → 最常变」的顺序拷贝各层
COPY --from=build /src/target/extracted/dependencies/ ./
COPY --from=build /src/target/extracted/spring-boot-loader/ ./
COPY --from=build /src/target/extracted/snapshot-dependencies/ ./
COPY --from=build /src/target/extracted/application/ ./

USER app
EXPOSE 8080

# 让 JVM 按容器的内存上限来定堆大小：容器给 512Mi，堆最多用 75% 也就是 384Mi，
# 剩下的留给线程栈、元空间等堆外内存。不设的话，内存一超就被 K8s 以 OOMKilled 杀掉。
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=75 -XX:+ExitOnOutOfMemoryError"

# 用 exec 形式（JSON 数组）启动，java 就是 1 号进程，能直接收到 K8s 发来的 SIGTERM，优雅停机才会生效。
# 写成 "sh -c java ..." 的话，SIGTERM 发给了 sh，java 收不到。
ENTRYPOINT ["java", "org.springframework.boot.loader.launch.JarLauncher"]
