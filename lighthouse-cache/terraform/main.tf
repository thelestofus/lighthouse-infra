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

resource "docker_image" "redis" {
  name         = "redis:7.4-alpine@sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe"
  keep_locally = true
}

resource "docker_network" "cache" {
  name     = "lighthouse-cache"
  internal = true
}

resource "docker_container" "redis" {
  name          = "lighthouse-redis"
  image         = docker_image.redis.image_id
  restart       = "unless-stopped"
  user          = "redis"
  memory        = 128
  memory_swap   = 128
  read_only     = true
  command       = ["sh", "-c", "exec redis-server --save '' --appendonly no --maxmemory 64mb --maxmemory-policy allkeys-lru"]
  security_opts = ["no-new-privileges:true"]

  capabilities {
    drop = ["ALL"]
  }

  networks_advanced {
    name = docker_network.cache.name
  }

  healthcheck {
    test     = ["CMD", "redis-cli", "ping"]
    interval = "10s"
    timeout  = "3s"
    retries  = 5
  }

  log_opts = {
    max-size = "20m"
    max-file = "5"
  }
}
