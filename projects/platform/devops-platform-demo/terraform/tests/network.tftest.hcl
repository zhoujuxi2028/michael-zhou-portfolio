# REQ-DVP-017 — network segmentation assertions (mock provider, no AWS needed)
# Run: terraform init -backend=false && terraform test   (Terraform >= 1.7)
# apply (not plan) so the mock provider fills computed SG ids used in cross-references.

mock_provider "aws" {}

variables {
  environment              = "dev"
  project_name             = "portfolio"
  skip_aws_provider_checks = true
}

run "web_tier_only_exposes_https_to_allowed_cidrs" {
  command = apply

  assert {
    condition = length(aws_vpc_security_group_ingress_rule.web_https) > 0 && alltrue([
      for r in aws_vpc_security_group_ingress_rule.web_https :
      r.from_port == 443 && r.to_port == 443 && r.ip_protocol == "tcp" && contains(var.allowed_ingress_cidrs, r.cidr_ipv4)
    ])
    error_message = "web SG must allow only tcp/443 from allowed_ingress_cidrs"
  }
}

run "tiers_only_accept_traffic_from_the_tier_above" {
  command = apply

  assert {
    condition = (
      aws_vpc_security_group_ingress_rule.app_from_web.referenced_security_group_id == aws_security_group.web.id &&
      aws_vpc_security_group_ingress_rule.app_from_web.from_port == 8080 &&
      aws_vpc_security_group_ingress_rule.app_from_web.to_port == 8080
    )
    error_message = "app SG must accept only tcp/8080 from the web SG"
  }
  assert {
    condition = (
      aws_vpc_security_group_ingress_rule.db_from_app.referenced_security_group_id == aws_security_group.app.id &&
      aws_vpc_security_group_ingress_rule.db_from_app.from_port == 5432 &&
      aws_vpc_security_group_ingress_rule.db_from_app.to_port == 5432
    )
    error_message = "db SG must accept only tcp/5432 from the app SG"
  }
  assert {
    condition = (
      aws_vpc_security_group_egress_rule.web_to_app.referenced_security_group_id == aws_security_group.app.id &&
      aws_vpc_security_group_egress_rule.app_to_db.referenced_security_group_id == aws_security_group.db.id
    )
    error_message = "egress must be limited to the next tier"
  }
  assert {
    condition = !anytrue([
      for r in [aws_vpc_security_group_egress_rule.web_to_app, aws_vpc_security_group_egress_rule.app_to_db] :
      r.security_group_id == aws_security_group.db.id
    ])
    error_message = "db SG must have no egress rules"
  }
}

run "no_security_group_rule_is_open_to_the_internet" {
  command = apply

  assert {
    condition = !anytrue(concat(
      [for r in aws_vpc_security_group_ingress_rule.web_https : r.cidr_ipv4 == "0.0.0.0/0"],
      [for r in [
        aws_vpc_security_group_ingress_rule.app_from_web,
        aws_vpc_security_group_ingress_rule.db_from_app,
        aws_vpc_security_group_egress_rule.web_to_app,
        aws_vpc_security_group_egress_rule.app_to_db,
      ] : r.cidr_ipv4 == "0.0.0.0/0"]
    ))
    error_message = "no SG rule may allow 0.0.0.0/0"
  }
}

run "private_subnet_nacl_allows_only_needed_ports_from_vpc" {
  command = apply

  assert {
    condition = alltrue([
      for r in [aws_network_acl_rule.private_in_app, aws_network_acl_rule.private_in_ephemeral, aws_network_acl_rule.private_out_ephemeral] :
      r.rule_action == "allow" && r.protocol == "tcp" && r.cidr_block == aws_vpc.main.cidr_block
    ])
    error_message = "private NACL allow rules must be tcp from/to the VPC CIDR only (no protocol -1 / all ports)"
  }
  assert {
    condition = (
      aws_network_acl_rule.private_in_app.from_port == 8080 && aws_network_acl_rule.private_in_app.to_port == 8080 &&
      aws_network_acl_rule.private_in_app.egress == false
    )
    error_message = "inbound app rule must be tcp/8080"
  }
  assert {
    condition = alltrue([
      for r in [aws_network_acl_rule.private_in_ephemeral, aws_network_acl_rule.private_out_ephemeral] :
      r.from_port == 1024 && r.to_port == 65535
    ]) && aws_network_acl_rule.private_out_ephemeral.egress == true
    error_message = "stateless NACL needs ephemeral 1024-65535 for return traffic in both directions"
  }
}

run "private_subnet_nacl_denies_everything_else" {
  command = apply

  assert {
    condition = alltrue([
      for r in [aws_network_acl_rule.private_in_deny_all, aws_network_acl_rule.private_out_deny_all] :
      r.rule_action == "deny" && r.cidr_block == "0.0.0.0/0" && r.rule_number > aws_network_acl_rule.private_in_ephemeral.rule_number
    ])
    error_message = "private NACL must end with an explicit deny-all evaluated after the allow rules"
  }
  assert {
    condition     = aws_network_acl_rule.private_in_deny_all.egress == false && aws_network_acl_rule.private_out_deny_all.egress == true
    error_message = "deny-all must exist for both directions"
  }
  assert {
    condition     = contains(aws_network_acl.private.subnet_ids, aws_subnet.private.id)
    error_message = "private NACL must be associated with the private subnet"
  }
}

run "rejects_internet_wide_ingress_cidr" {
  command = plan

  variables {
    allowed_ingress_cidrs = ["0.0.0.0/0"]
  }

  expect_failures = [var.allowed_ingress_cidrs]
}
