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

resource "docker_network" "platform" {
  name = "hackathon-platform"
}

resource "docker_volume" "rabbitmq" {
  name = "hackathon-rabbitmq-data"
  lifecycle {
    prevent_destroy = true
  }
}

resource "docker_volume" "prometheus" {
  name = "hackathon-prometheus-data"
  lifecycle {
    prevent_destroy = true
  }
}

resource "docker_volume" "grafana" {
  name = "hackathon-grafana-data"
  lifecycle {
    prevent_destroy = true
  }
}

resource "docker_volume" "loki" {
  name = "hackathon-loki-data"
  lifecycle {
    prevent_destroy = true
  }
}
