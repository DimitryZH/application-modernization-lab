FROM golang:1.24.3-alpine AS build
WORKDIR /probe
COPY go.mod go.sum probe.go ./
RUN CGO_ENABLED=0 go build -mod=readonly -o /probe-client ./probe.go
FROM scratch
ARG SOURCE_REVISION=development
LABEL org.opencontainers.image.revision=$SOURCE_REVISION
COPY --from=build /probe-client /probe-client
ENTRYPOINT ["/probe-client"]
