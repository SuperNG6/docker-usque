variable "GO_VERSION" { default = "1.27.5" }
variable "USQUE_REF" { default = "main" }
variable "IMAGE_TAG" { default = "main" }
variable "DOCKER_IMAGE" { default = "superng6/usque" }
variable "GHCR_IMAGE" { default = "ghcr.io/superng6/usque" }
variable "SOURCE_DIR" { default = "" }
variable "CACHE_WRITER" { default = "" }

group "default" {
  targets = ["lite", "tun"]
}

target "_common" {
  context = "."
  contexts = SOURCE_DIR == "" ? {} : { upstream = SOURCE_DIR }
  platforms = [
    "linux/amd64", "linux/amd64/v2", "linux/amd64/v3",
    "linux/arm64", "linux/arm/v7", "linux/arm/v6"
  ]
  args = {
    GO_VERSION = GO_VERSION
    USQUE_REF  = USQUE_REF
  }
  cache-from = CACHE_WRITER == "" ? [] : ["type=gha,scope=usque"]
}

# 两个目标共用 builder，由其中一个写回缓存，避免并发覆盖。
target "lite" {
  inherits = ["_common"]
  args = { BUILD_VARIANT = "lite" }
  tags = ["${DOCKER_IMAGE}:${IMAGE_TAG}", "${GHCR_IMAGE}:${IMAGE_TAG}"]
  cache-to = CACHE_WRITER == "lite" ? ["type=gha,mode=max,scope=usque,ignore-error=true"] : []
}

target "tun" {
  inherits = ["_common"]
  args = { BUILD_VARIANT = "tun" }
  tags = ["${DOCKER_IMAGE}:${IMAGE_TAG}-tun", "${GHCR_IMAGE}:${IMAGE_TAG}-tun"]
  cache-to = CACHE_WRITER == "tun" ? ["type=gha,mode=max,scope=usque,ignore-error=true"] : []
}
