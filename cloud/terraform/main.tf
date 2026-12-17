terraform {
  required_version = ">= 1.6.0"
  required_providers {
    oci = {
      source  = "oracle/oci"
      version = ">= 6.0, < 9.0"
    }
  }
}

variable "region" { type = string }
variable "compartment_id" { type = string }
variable "availability_domain" { type = string }
variable "image_id" { type = string }
variable "ssh_public_key" {
  type = string
  validation {
    condition     = can(regex("^ssh-(ed25519|rsa) ", trimspace(var.ssh_public_key)))
    error_message = "Use the contents of an SSH public key."
  }
}
variable "admin_cidr" {
  type = string
  validation {
    condition     = can(cidrnetmask(var.admin_cidr)) && endswith(var.admin_cidr, "/32")
    error_message = "Use the administrator's public IPv4 address with a /32 mask."
  }
}

provider "oci" {
  region = var.region
}

resource "oci_core_vcn" "desk" {
  compartment_id = var.compartment_id
  cidr_blocks    = ["10.85.0.0/16"]
  display_name   = "saarthi"
}

resource "oci_core_internet_gateway" "gateway" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.desk.id
  enabled        = true
}

resource "oci_core_route_table" "public" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.desk.id
  route_rules {
    destination       = "0.0.0.0/0"
    destination_type  = "CIDR_BLOCK"
    network_entity_id = oci_core_internet_gateway.gateway.id
  }
}

resource "oci_core_security_list" "restricted" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.desk.id
  ingress_security_rules {
    source   = var.admin_cidr
    protocol = "6"
    tcp_options {
      min = 22
      max = 22
    }
  }
  egress_security_rules {
    destination = "0.0.0.0/0"
    protocol    = "all"
  }
}

resource "oci_core_subnet" "desk" {
  compartment_id    = var.compartment_id
  cidr_block        = "10.85.1.0/24"
  vcn_id            = oci_core_vcn.desk.id
  route_table_id    = oci_core_route_table.public.id
  security_list_ids = [oci_core_security_list.restricted.id]
}

resource "oci_core_instance" "desk" {
  compartment_id      = var.compartment_id
  availability_domain = var.availability_domain
  display_name        = "saarthi"
  shape               = "VM.Standard.A1.Flex"
  shape_config {
    ocpus         = 2
    memory_in_gbs = 12
  }
  create_vnic_details {
    subnet_id        = oci_core_subnet.desk.id
    assign_public_ip = true
  }
  source_details {
    source_type             = "image"
    source_id               = var.image_id
    boot_volume_size_in_gbs = 50
  }
  metadata = {
    ssh_authorized_keys = trimspace(var.ssh_public_key)
    user_data           = base64encode(file("${path.module}/init.yaml"))
  }
  instance_options {
    are_legacy_imds_endpoints_disabled = true
  }
  lifecycle {
    prevent_destroy = true
  }
}

output "public_ip" {
  value = oci_core_instance.desk.public_ip
}
