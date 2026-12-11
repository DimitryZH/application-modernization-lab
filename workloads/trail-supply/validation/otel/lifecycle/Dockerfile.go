# Reuse the workload's existing grpc-go version and dependency checksums.
FROM golang:1.24.3-alpine AS build
WORKDIR /probe
COPY src/checkoutservice/go.mod src/checkoutservice/go.sum ./
COPY validation/otel/lifecycle/health.go ./
RUN CGO_ENABLED=0 go build -mod=readonly -o /health-client health.go
FROM scratch
COPY --from=build /health-client /health-client
ENTRYPOINT ["/health-client"]
