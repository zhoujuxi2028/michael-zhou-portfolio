# Cloud Monitoring Platform

## 项目状态

这是一个 IoT 云监控平台的**原型与技术验证资料集**，不是已交付或可整体启动的全栈产品。仓库公开了部分 Java POC、AEP 集成代码和设计文档；各目录是独立验证项目，不构成一套完整系统。

## 仓库包含的内容

### 本地模拟数据：产品状态查询 POC

[`prototype/poc/simple-product-status-query/`](./prototype/poc/simple-product-status-query/README.md) 提供 Spring Boot REST API 源码和单元测试。它使用 H2 内存数据库配置，但查询服务通过代码生成模拟设备、项目和状态数据；设计上不连接真实设备、AEP 或外部 MySQL。

该 POC 的预期运行方式是使用 JDK 8+、Maven 3.6+，在仓库根目录执行：

```bash
cd cloud-monitoring-platform/prototype/poc/simple-product-status-query
mvn test
mvn spring-boot:run
```

但目前 `mvn test` 会因 `VendorBAuthExample.java` 编译错误而失败，因此该 POC **当前不能视为已验证可运行**。服务预期监听 `http://localhost:8080`；查询接口为 `POST /api/product-status/queryByLbsId`，健康检查为 `GET /api/product-status/health`。请求示例和其他接口见该 POC 的 README。

### 有代码，但需要外部平台或各自环境

- [AEP 集成目录](./prototype/aep-integration/README.md)：包含 Phase 1 查询、Phase 1.1 数据导出和 Phase 2 注册等 Java 代码、脚本、测试及部分 SDK JAR。真实调用需要自行提供有效的 AEP 凭据、网络访问和对应目录要求的 Java / 构建环境；凭据和生产服务不由本仓库提供。
- [电信 API 验证 POC](./prototype/poc/telecom-api-validation/README.md)：包含验证代码和 SDK 依赖，实际 API 验证依赖外部服务与有效授权。
- [IoT 查询验证目录](./prototype/poc/iot-query-validation/README.md)：目前主要是说明、Maven 配置和连接测试脚本，不包含 README 所描述的完整 Java REST 服务源码。

以上集成代码不等于已部署、持续运行或经过当前环境验证的生产系统。请按各子目录说明检查其依赖和配置，不要将文档中的示例配置当作有效凭据。

### 设计文档与未完成验证材料

- [Phase 1 需求](./prototype/docs/requirements/requirements-phase1-device-query-v1.0.md)、[架构设计](./prototype/docs/architecture/architecture-design-phase1-v1.0.md)和[数据库设计](./prototype/docs/architecture/database-design-phase1-v1.0.sql)是设计材料，不代表对应系统代码已实现。
- [`backend-validation`](./prototype/poc/backend-validation/README.md) 目前只有 README，没有其文档中列出的 Maven 配置和应用源码。
- [`docker-compose.yml`](./prototype/poc/docker-compose.yml) 与 [`docker-compose-hybrid.yml`](./prototype/poc/docker-compose-hybrid.yml) 引用仓库中不存在的 `prototype/poc/backend/` 构建目录，不能按现有配置启动完整应用栈。

## 尚未包含的产品能力

仓库没有经当前构建验证可运行的完整应用，也没有完整的 Vue Web 前端、uni-app 移动端、主后端、生产数据库集成或部署环境。实时监控、告警、GIS 地图、Flowable 工作流、微信集成、WebSocket、多租户等属于目标方案或文档中描述的能力，不应视为已完成产品功能。

## 相关入口

- [项目选择分析报告](./docs/云监控系统项目选择分析报告.md)
- [原型文档索引](./prototype/docs/README.md)
- [产品状态查询 POC](./prototype/poc/simple-product-status-query/README.md)
- [AEP 集成说明](./prototype/aep-integration/README.md)
