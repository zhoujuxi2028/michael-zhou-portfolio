# REQ-DVP-017 — Network segmentation / firewall as code
# Three tiers with least-privilege security groups and a stateless NACL on the private subnet:
#   allowed_ingress_cidrs --443--> web SG --8080--> app SG --5432--> db SG
# No rule allows 0.0.0.0/0; it only appears in the NACL deny-all rules.
# Azure equivalent (NSG + ASG): examples/azure-nsg/ · Guide: docs/guides/NETWORK-SECURITY.md

resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(local.resource_tags, { Name = "${local.name_prefix}-vpc" })
}

resource "aws_subnet" "public" {
  vpc_id     = aws_vpc.main.id
  cidr_block = cidrsubnet(var.vpc_cidr, 8, 1)

  tags = merge(local.resource_tags, { Name = "${local.name_prefix}-public", Tier = "web" })
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = cidrsubnet(var.vpc_cidr, 8, 2)

  tags = merge(local.resource_tags, { Name = "${local.name_prefix}-private", Tier = "app-db" })
}

# ------------------------------------------------------------------------------
# Security groups (stateful) — rules are separate resources to avoid SG reference cycles
# ------------------------------------------------------------------------------

resource "aws_security_group" "web" {
  name        = "${local.name_prefix}-web"
  description = "Web tier: HTTPS from allowed CIDRs only"
  vpc_id      = aws_vpc.main.id

  tags = merge(local.resource_tags, { Name = "${local.name_prefix}-web" })
}

resource "aws_security_group" "app" {
  name        = "${local.name_prefix}-app"
  description = "App tier: traffic from the web tier only"
  vpc_id      = aws_vpc.main.id

  tags = merge(local.resource_tags, { Name = "${local.name_prefix}-app" })
}

resource "aws_security_group" "db" {
  name        = "${local.name_prefix}-db"
  description = "DB tier: PostgreSQL from the app tier only, no egress"
  vpc_id      = aws_vpc.main.id

  tags = merge(local.resource_tags, { Name = "${local.name_prefix}-db" })
}

resource "aws_vpc_security_group_ingress_rule" "web_https" {
  for_each = toset(var.allowed_ingress_cidrs)

  security_group_id = aws_security_group.web.id
  description       = "HTTPS from ${each.value}"
  cidr_ipv4         = each.value
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

resource "aws_vpc_security_group_egress_rule" "web_to_app" {
  security_group_id            = aws_security_group.web.id
  description                  = "To app tier"
  referenced_security_group_id = aws_security_group.app.id
  ip_protocol                  = "tcp"
  from_port                    = 8080
  to_port                      = 8080
}

resource "aws_vpc_security_group_ingress_rule" "app_from_web" {
  security_group_id            = aws_security_group.app.id
  description                  = "From web tier"
  referenced_security_group_id = aws_security_group.web.id
  ip_protocol                  = "tcp"
  from_port                    = 8080
  to_port                      = 8080
}

resource "aws_vpc_security_group_egress_rule" "app_to_db" {
  security_group_id            = aws_security_group.app.id
  description                  = "To db tier"
  referenced_security_group_id = aws_security_group.db.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
}

resource "aws_vpc_security_group_ingress_rule" "db_from_app" {
  security_group_id            = aws_security_group.db.id
  description                  = "PostgreSQL from app tier"
  referenced_security_group_id = aws_security_group.app.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
}

# ------------------------------------------------------------------------------
# Private subnet NACL (stateless) — port-scoped VPC traffic only, explicit deny-all last
# ------------------------------------------------------------------------------

resource "aws_network_acl" "private" {
  vpc_id     = aws_vpc.main.id
  subnet_ids = [aws_subnet.private.id]

  tags = merge(local.resource_tags, { Name = "${local.name_prefix}-private-nacl" })
}

# Stateless: return traffic needs the ephemeral range explicitly. Intra-subnet app -> db traffic
# does not cross the NACL. No protocol "-1" allow rules (Trivy AWS-0102).
resource "aws_network_acl_rule" "private_in_app" {
  network_acl_id = aws_network_acl.private.id
  rule_number    = 100
  egress         = false
  protocol       = "tcp"
  rule_action    = "allow"
  cidr_block     = aws_vpc.main.cidr_block
  from_port      = 8080
  to_port        = 8080
}

resource "aws_network_acl_rule" "private_in_ephemeral" {
  network_acl_id = aws_network_acl.private.id
  rule_number    = 110
  egress         = false
  protocol       = "tcp"
  rule_action    = "allow"
  cidr_block     = aws_vpc.main.cidr_block
  from_port      = 1024
  to_port        = 65535
}

resource "aws_network_acl_rule" "private_out_ephemeral" {
  network_acl_id = aws_network_acl.private.id
  rule_number    = 100
  egress         = true
  protocol       = "tcp"
  rule_action    = "allow"
  cidr_block     = aws_vpc.main.cidr_block
  from_port      = 1024
  to_port        = 65535
}

resource "aws_network_acl_rule" "private_in_deny_all" {
  network_acl_id = aws_network_acl.private.id
  rule_number    = 32766
  egress         = false
  protocol       = "-1"
  rule_action    = "deny"
  cidr_block     = "0.0.0.0/0"
}

resource "aws_network_acl_rule" "private_out_deny_all" {
  network_acl_id = aws_network_acl.private.id
  rule_number    = 32766
  egress         = true
  protocol       = "-1"
  rule_action    = "deny"
  cidr_block     = "0.0.0.0/0"
}
