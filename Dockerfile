# ---- build ----
ARG GO_VERSION=1.27.5
FROM --platform=$BUILDPLATFORM golang:${GO_VERSION}-alpine AS checkout
RUN apk add --no-cache git
WORKDIR /src
ARG USQUE_REPO="https://github.com/Diniboy1123/usque.git"
ARG USQUE_REF=main
RUN (git clone --depth=1 --branch "$USQUE_REF" "$USQUE_REPO" . || \
     (git clone "$USQUE_REPO" . && git checkout "$USQUE_REF")) && \
    git log -1 --format='%h %cI' > .usque-revision && rm -rf .git

# CI 通过名为 upstream 的构建上下文传入已检出的源码，跳过 checkout。
FROM scratch AS upstream
COPY --from=checkout /src/ /

FROM --platform=$BUILDPLATFORM golang:${GO_VERSION}-alpine AS builder
WORKDIR /src
COPY --from=upstream /go.mod /go.sum ./
RUN go mod download
COPY --from=upstream / ./

# 最后才引入目标平台参数，所有平台和变体共用上面的依赖层。
ARG TARGETOS
ARG TARGETARCH
ARG TARGETVARIANT
ARG USQUE_REF=main
RUN --mount=type=cache,target=/root/.cache/go-build \
    set -eu; \
    case "$TARGETARCH/$TARGETVARIANT" in \
      amd64/v2|amd64/v3) export GOAMD64="$TARGETVARIANT" ;; \
      arm/v6|arm/v7) export GOARM="${TARGETVARIANT#v}" ;; \
    esac; \
    read -r commit date < .usque-revision; \
    pkg=github.com/Diniboy1123/usque/cmd; \
    CGO_ENABLED=0 GOOS="$TARGETOS" GOARCH="$TARGETARCH" go build -trimpath \
      -ldflags="-s -w -X $pkg.version=$USQUE_REF -X $pkg.commit=$commit -X $pkg.date=$date" \
      -o /out/usque .

# ---- runtime ----
FROM alpine
ARG USQUE_REF=main
ARG BUILD_VARIANT=lite
ENV USQUE_VERSION="${USQUE_REF}" \
    USQUE_IMAGE_VARIANT="${BUILD_VARIANT}"
RUN if [ "$BUILD_VARIANT" = "tun" ]; then \
      apk add --no-cache ca-certificates tzdata iproute2; \
    else \
      apk add --no-cache ca-certificates; \
    fi
WORKDIR /app

COPY --from=builder /out/usque /bin/usque
COPY --chmod=755 docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

VOLUME ["/app"]
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
