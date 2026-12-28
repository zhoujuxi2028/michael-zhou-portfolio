# REQ-DVP-017 — Azure equivalent of ../../network.tf (validate-only: no subscription required)
#   AWS security group  -> Application Security Group (ASG) + NSG rule referencing it
#   AWS NACL on subnet  -> NSG associated with the subnet (stateful, priority-ordered)
# Run: terraform init -backend=false && terraform validate

terraform {
  required_version = ">= 1.7"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}

provider "azurerm" {
  features {}
}

variable "location" {
  type    = string
  default = "westeurope"
}

variable "name_prefix" {
  type    = string
  default = "portfolio-dev"
}

variable "vnet_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "allowed_ingress_cidrs" {
  description = "Source prefixes allowed to reach the web tier on 443 (never Internet / *)"
  type        = list(string)
  default     = ["203.0.113.0/24"]

  validation {
    condition     = alltrue([for c in var.allowed_ingress_cidrs : !contains(["0.0.0.0/0", "*", "Internet", "Any"], c)])
    error_message = "allowed_ingress_cidrs must not open the web tier to the whole internet."
  }
}

resource "azurerm_resource_group" "net" {
  name     = "${var.name_prefix}-network-rg"
  location = var.location
}

resource "azurerm_virtual_network" "main" {
  name                = "${var.name_prefix}-vnet"
  location            = azurerm_resource_group.net.location
  resource_group_name = azurerm_resource_group.net.name
  address_space       = [var.vnet_cidr]
}

resource "azurerm_subnet" "public" {
  name                 = "public"
  resource_group_name  = azurerm_resource_group.net.name
  virtual_network_name = azurerm_virtual_network.main.name
  address_prefixes     = [cidrsubnet(var.vnet_cidr, 8, 1)]
}

resource "azurerm_subnet" "private" {
  name                 = "private"
  resource_group_name  = azurerm_resource_group.net.name
  virtual_network_name = azurerm_virtual_network.main.name
  address_prefixes     = [cidrsubnet(var.vnet_cidr, 8, 2)]
}

# Tier membership (≈ AWS SG identity): NICs of each tier join the matching ASG.
resource "azurerm_application_security_group" "tier" {
  for_each            = toset(["web", "app", "db"])
  name                = "${var.name_prefix}-${each.key}-asg"
  location            = azurerm_resource_group.net.location
  resource_group_name = azurerm_resource_group.net.name
}

# Public subnet NSG: HTTPS from allowed prefixes to the web tier only.
resource "azurerm_network_security_group" "public" {
  name                = "${var.name_prefix}-public-nsg"
  location            = azurerm_resource_group.net.location
  resource_group_name = azurerm_resource_group.net.name

  security_rule {
    name                                       = "allow-https-from-allowed"
    priority                                   = 100
    direction                                  = "Inbound"
    access                                     = "Allow"
    protocol                                   = "Tcp"
    source_port_range                          = "*"
    destination_port_range                     = "443"
    source_address_prefixes                    = var.allowed_ingress_cidrs
    destination_application_security_group_ids = [azurerm_application_security_group.tier["web"].id]
    description                                = "HTTPS from allowed CIDRs to web tier"
  }

  security_rule {
    name                       = "deny-all-inbound"
    priority                   = 4096
    direction                  = "Inbound"
    access                     = "Deny"
    protocol                   = "*"
    source_port_range          = "*"
    destination_port_range     = "*"
    source_address_prefix      = "*"
    destination_address_prefix = "*"
    description                = "Explicit deny (overrides AllowVnetInBound default)"
  }
}

# Private subnet NSG: web -> app 8080, app -> db 5432, everything else denied.
resource "azurerm_network_security_group" "private" {
  name                = "${var.name_prefix}-private-nsg"
  location            = azurerm_resource_group.net.location
  resource_group_name = azurerm_resource_group.net.name

  security_rule {
    name                                       = "allow-app-from-web"
    priority                                   = 100
    direction                                  = "Inbound"
    access                                     = "Allow"
    protocol                                   = "Tcp"
    source_port_range                          = "*"
    destination_port_range                     = "8080"
    source_application_security_group_ids      = [azurerm_application_security_group.tier["web"].id]
    destination_application_security_group_ids = [azurerm_application_security_group.tier["app"].id]
    description                                = "Web tier to app tier"
  }

  security_rule {
    name                                       = "allow-db-from-app"
    priority                                   = 110
    direction                                  = "Inbound"
    access                                     = "Allow"
    protocol                                   = "Tcp"
    source_port_range                          = "*"
    destination_port_range                     = "5432"
    source_application_security_group_ids      = [azurerm_application_security_group.tier["app"].id]
    destination_application_security_group_ids = [azurerm_application_security_group.tier["db"].id]
    description                                = "App tier to PostgreSQL"
  }

  security_rule {
    name                       = "deny-all-inbound"
    priority                   = 4096
    direction                  = "Inbound"
    access                     = "Deny"
    protocol                   = "*"
    source_port_range          = "*"
    destination_port_range     = "*"
    source_address_prefix      = "*"
    destination_address_prefix = "*"
    description                = "Explicit deny (overrides AllowVnetInBound default)"
  }
}

resource "azurerm_subnet_network_security_group_association" "public" {
  subnet_id                 = azurerm_subnet.public.id
  network_security_group_id = azurerm_network_security_group.public.id
}

resource "azurerm_subnet_network_security_group_association" "private" {
  subnet_id                 = azurerm_subnet.private.id
  network_security_group_id = azurerm_network_security_group.private.id
}
