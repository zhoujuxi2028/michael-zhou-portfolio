# REQ-DVP-017 — 网络安全 / 防火墙即代码 实施计划

**Branch:** `feature/dvp-017-network-security` · **方案:** A（AWS SG + NACL 在 LocalStack 真实 apply；Azure NSG 等价模块只做 validate）

## 背景

能力矩阵的「已知边界」写着"网络安全仅 NetworkPolicy；无防火墙演示"，对应 JD 里的 "Networking concepts, firewalls, and secure access management"。

## 1. 设计：三层网络 + 最小放行

```
allowed_ingress_cidrs (默认 203.0.113.0/24, TEST-NET-3)
   │ 443
   ▼
[web SG] ──8080──▶ [app SG] ──5432──▶ [db SG]
 public subnet       private subnet      private subnet
                     └─ NACL：只放行 VPC CIDR，其余显式 DENY
```

| 资源（`terraform/network.tf`） | 规则 |
|---|---|
| `aws_vpc` | `10.20.0.0/16`（按环境用 tfvars 区分） |
| `aws_subnet` ×2 | public `/24`、private `/24` |
| `aws_security_group.web` | ingress 443，只来自 `var.allowed_ingress_cidrs`；egress 8080 只到 app SG |
| `aws_security_group.app` | ingress 8080 只来自 web SG；egress 5432 只到 db SG |
| `aws_security_group.db` | ingress 5432 只来自 app SG；无 egress |
| `aws_network_acl.private` | 入站和出站都只允许 VPC CIDR；末尾显式 `deny 0.0.0.0/0`（规则 32766） |

- 所有规则带 `description`；**任何规则都不出现 `0.0.0.0/0` 的放行**（只出现在 NACL 的 deny 里），满足 Trivy IaC 的 HIGH/CRITICAL 门禁
- 用独立的 `aws_vpc_security_group_ingress_rule` / `egress_rule` 资源，不写 inline 规则，避免互相引用时出现循环依赖
- `provider.tf` 的 endpoints 加 `ec2`；`docker-compose.localstack.yml` 的 `SERVICES` 加 `ec2`
- VPC Flow Logs 不做（Trivy 只报 MEDIUM，不阻断）；写进文档的后续项

## 2. Azure 等价（`terraform/examples/azure-nsg/`，独立 root）

| AWS | Azure |
|---|---|
| Security Group（有状态，挂在 ENI 上） | NSG 挂在 NIC 上 |
| NACL（无状态，挂在子网上） | NSG 挂在 subnet 上（有状态；按 priority 排序） |
| SG 之间互相引用 | Application Security Group（ASG） |

azurerm 模块：3 个 NSG + ASG + 规则按 priority 排序，最后一条 `DenyAllInbound`。CI 只做 `init -backend=false` + `validate` + `fmt`，不需要订阅。

## 3. 测试（TDD）

| 测试 | 断言 | 运行方式 |
|---|---|---|
| `terraform/tests/network.tftest.hcl`（mock_provider） | ① web 只有 443，且只来自 `allowed_ingress_cidrs` ② app 只接受来自 web SG 的流量，db 只接受来自 app SG 的 ③ 没有任何 ingress/egress 放行 `0.0.0.0/0` ④ NACL 有显式 deny，allow 规则都只针对 VPC CIDR ⑤ db 没有 egress | CI `terraform test`；本地用 `hashicorp/terraform:1.7.5` 镜像（本机 TF 是 1.5.7） |
| `tests/test-network-localstack.sh` | LocalStack 上 apply 后用 `aws ec2 describe-security-groups` / `describe-network-acls` 回读规则，与预期一致 | 本地手动（需要 docker）；不进 CI |
| Trivy IaC | 新资源不引入 HIGH/CRITICAL | CI 现有 job |

RED：先写 tftest，资源不存在 → 失败。

## 4. 文档

- `docs/guides/NETWORK-SECURITY.md`：拓扑、规则表、AWS↔Azure 对照、本地验证、后续项（Flow Logs、WAF）
- 能力矩阵：新增「网络安全」行；「已知边界」的网络行改为"无 WAF / VPN / Flow Logs"
- README / CLAUDE.md / REQUIREMENTS / INDEX：登记 017

## 5. 验证

```bash
docker run --rm -v "$PWD/terraform:/w" -w /w hashicorp/terraform:1.7.5 init -backend=false
docker run --rm -v "$PWD/terraform:/w" -w /w hashicorp/terraform:1.7.5 test
bash tests/test-network-localstack.sh   # LocalStack apply + 回读
```

**前置:** OrbStack 启动。**不在范围内:** 真实 AWS / Azure、WAF、VPN、Flow Logs。
