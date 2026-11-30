# Network Security — 防火墙即代码（REQ-DVP-017）

三层网络分段 + 最小放行，用 Terraform 管理。AWS 版在 LocalStack 上真实 apply；Azure 等价版只做 `validate`（订阅已到期）。

| 文件 | 内容 |
|---|---|
| [`terraform/network.tf`](../../terraform/network.tf) | VPC、子网、3 个 Security Group、private 子网 NACL |
| [`terraform/tests/network.tftest.hcl`](../../terraform/tests/network.tftest.hcl) | mock provider 断言（CI `terraform test`） |
| [`tests/test-network-localstack.sh`](../../tests/test-network-localstack.sh) | LocalStack apply + EC2 API 回读（CI `DVP / Terraform LocalStack Network`；本地需要 docker） |
| [`terraform/examples/azure-nsg/main.tf`](../../terraform/examples/azure-nsg/main.tf) | Azure NSG + ASG 等价模块（CI `validate`） |

## 拓扑

```
allowed_ingress_cidrs（默认 203.0.113.0/24，TEST-NET-3 文档地址段）
   │ tcp/443
   ▼
[web SG] ──tcp/8080──▶ [app SG] ──tcp/5432──▶ [db SG]
 public 10.20.1.0/24     private 10.20.2.0/24
                         └─ NACL：tcp 8080 + 临时端口，仅限 VPC；其余显式 DENY
```

## 规则

**Security Group（有状态）**

| SG | 入站 | 出站 |
|---|---|---|
| web | tcp/443，来自 `allowed_ingress_cidrs` | tcp/8080 → app SG |
| app | tcp/8080，来自 web SG | tcp/5432 → db SG |
| db | tcp/5432，来自 app SG | **无**（Terraform 会删除 AWS 默认的"出站全放行"规则） |

**private 子网 NACL（无状态）**

| 方向 | 编号 | 动作 | 协议 / 端口 | 范围 |
|---|---|---|---|---|
| 入站 | 100 | allow | tcp 8080 | VPC CIDR |
| 入站 | 110 | allow | tcp 1024–65535（返回流量） | VPC CIDR |
| 出站 | 100 | allow | tcp 1024–65535（响应） | VPC CIDR |
| 双向 | 32766 | deny | 全部 | 0.0.0.0/0 |

app → db 都在 private 子网内，子网内部流量不经过 NACL，所以不需要单独放行 5432。

## 设计原则

| 原则 | 实现 |
|---|---|
| 默认拒绝 | SG 只写 allow；NACL 末尾显式 deny |
| 按层引用，不按 IP | SG 规则用 `referenced_security_group_id`；扩缩容不需要改规则 |
| 不对互联网开放 | 变量校验拒绝 `0.0.0.0/0`；`0.0.0.0/0` 只出现在 deny 规则里 |
| 端口最小化 | NACL 不使用 `protocol = "-1"` 的 allow 规则 —— 第一版用了，被 Trivy `AWS-0102`（CRITICAL）拦截后改为按端口放行 |
| 规则即代码 | 独立的 `aws_vpc_security_group_*_rule` 资源，避免 SG 之间互相引用造成循环依赖 |

## AWS ↔ Azure 对照

| 概念 | AWS（`network.tf`） | Azure（`examples/azure-nsg`） |
|---|---|---|
| 网络 | VPC | Virtual Network |
| 按层分组 | Security Group 挂在 ENI 上 | **Application Security Group**（ASG），NIC 加入对应的 ASG |
| 层与层之间的规则 | SG 规则引用另一个 SG | NSG 规则的 source / destination 是 ASG |
| 子网级过滤 | NACL：无状态，按编号从小到大匹配 | NSG 关联到子网：**有状态**，按 priority 从小到大匹配 |
| 默认行为 | 新 NACL 默认拒绝；SG 默认允许全部出站 | 内置 `AllowVnetInBound`（65000）→ 需要显式 `deny-all-inbound`（4096）覆盖 |
| 返回流量 | NACL 需要放行临时端口 | 有状态，不需要 |

## 验证

```bash
# CI 中自动运行（.github/workflows/dvp-terraform.yml）
terraform -chdir=terraform init -backend=false && terraform -chdir=terraform test
terraform -chdir=terraform/examples/azure-nsg init -backend=false && terraform -chdir=terraform/examples/azure-nsg validate

# 真实 apply 到隔离的 LocalStack，再用 EC2 API 读回规则（15 项；CI 中运行，本地约 1–2 分钟）
bash tests/test-network-localstack.sh
```

`test-network-localstack.sh` 会起一个独立的 LocalStack 容器（专用 docker network，不映射宿主机端口，state 存在临时目录），不会影响其他正在运行的 LocalStack；在 terraform 目录的副本上加 `backend_override.tf`（本地 backend），仓库的 S3 backend 不受影响。本机 Terraform 是 1.5.7，脚本用 `hashicorp/terraform:1.7.5` 镜像。

> LocalStack 对 `protocol = -1` 的 NACL 规则返回端口范围 `0-0`（真实 AWS 不返回 PortRange），测试两种都接受。

## 不在范围内 / 后续

| 项 | 说明 |
|---|---|
| VPC Flow Logs | Trivy 报 MEDIUM（不阻断）；需要 CloudWatch Logs + IAM role |
| WAF / VPN / NAT | 未实现 |
| 真实 AWS / Azure apply | 无账号；AWS 用 LocalStack，Azure 只做 validate |
