# syntax=docker/dockerfile:1
# Build context là thư mục gốc dự án:
#   docker build -f mb_01_api/chat-server/Dockerfile .

# ---------- Stage 1: build ----------
FROM eclipse-temurin:25-jdk AS build
WORKDIR /build

COPY mb_01_api/chat-server/.mvn/ .mvn/
COPY mb_01_api/chat-server/mvnw pom.xml ./

# Cần đủ POM của mọi module khai báo trong POM gốc
COPY mb_01_api/contract/pom.xml    mb_01_api/contract/
COPY mb_01_api/chat-api/pom.xml    mb_01_api/chat-api/
COPY mb_01_api/chat-server/pom.xml mb_01_api/chat-server/

COPY mb_01_api/contract/src/    mb_01_api/contract/src/
COPY mb_01_api/chat-api/src/    mb_01_api/chat-api/src/
COPY mb_01_api/chat-server/src/ mb_01_api/chat-server/src/

# -am: build luôn contract và chat-api mà chat-server phụ thuộc
RUN --mount=type=cache,target=/root/.m2 \
    sh ./mvnw -B -ntp -pl :chat-server -am -Dmaven.test.skip=true package

# ---------- Stage 2: run ----------
FROM eclipse-temurin:25-jre-alpine
WORKDIR /app
COPY --from=build /build/mb_01_api/chat-server/target/chat-server.jar /app/server.jar
USER 10001:10001
EXPOSE 8888
HEALTHCHECK --interval=10s --timeout=5s --start-period=60s --retries=5 \
    CMD wget -q -O /dev/null http://127.0.0.1:8888/api/v1/chat/health/ready || exit 1
ENTRYPOINT ["java", "-jar", "/app/server.jar"]
