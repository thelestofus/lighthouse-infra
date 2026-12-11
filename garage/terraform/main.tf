terraform {
  required_version = ">= 1.8, < 2.0"

  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "4.7.0"
    }
  }
}

provider "docker" {
  host = "unix:///var/run/docker.sock"
}

variable "node" {
  type = string
  validation {
    condition     = contains(["vm01", "vm02", "vm03"], var.node)
    error_message = "Select vm01, vm02, or vm03."
  }
}

locals {
  address = {
    vm01 = "10.208.1.11"
    vm02 = "10.208.1.24"
    vm03 = "10.208.1.40"
  }[var.node]
}

resource "docker_image" "garage" {
  name         = "dxflrs/garage:v2.6.0@sha256:4b5a318fc9fe2fbec5d3af590eeafe05d83492e6411266fa0b9e215c20264013"
  keep_locally = true
}

resource "docker_volume" "garage" {
  for_each = toset(["meta", "data"])
  name     = "hackathon-garage-${each.key}"

  lifecycle {
    prevent_destroy = true
  }
}

resource "docker_container" "garage" {
  name        = "hackathon-garage"
  image       = docker_image.garage.image_id
  restart     = "unless-stopped"
  hostname    = "hack26-g6-${var.node}"
  memory      = 1024
  memory_swap = 2048

  upload {
    file = "/etc/garage.toml"
    content = templatefile("${path.module}/garage.toml.tftpl", {
      address = local.address
    })
  }

  mounts {
    type      = "bind"
    source    = "/etc/hackathon-garage/rpc-secret"
    target    = "/etc/garage-rpc-secret"
    read_only = true
  }

  dynamic "mounts" {
    for_each = docker_volume.garage
    content {
      type   = "volume"
      source = mounts.value.name
      target = "/var/lib/garage/${mounts.key}"
    }
  }

  ports {
    ip       = "127.0.0.1"
    internal = 3900
    external = 3900
  }

  ports {
    ip       = local.address
    internal = 3901
    external = 3901
  }
}
