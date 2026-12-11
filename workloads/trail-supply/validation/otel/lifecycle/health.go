// Copyright 2026 Online Shop contributors. SPDX-License-Identifier: Apache-2.0
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"sync"
	"time"

	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"
	health "google.golang.org/grpc/health/grpc_health_v1"
)

func main() {
	if len(os.Args) != 2 {
		panic("usage: health-client host:port")
	}
	start := time.Now()
	var mu sync.Mutex
	requests, failures := 0, 0
	var wg sync.WaitGroup
	for worker := 0; worker < 2; worker++ {
		wg.Add(1)
		go func(worker int) {
			defer wg.Done()
			time.Sleep(time.Duration(worker) * 5 * time.Second)
			for time.Since(start) < 45*time.Second {
				tick := time.Now()
				ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
				// Match kube-style connect/check/close rather than a reused channel.
				conn, err := grpc.DialContext(ctx, os.Args[1], grpc.WithBlock(), grpc.WithTransportCredentials(insecure.NewCredentials()))
				if err == nil {
					var response *health.HealthCheckResponse
					response, err = health.NewHealthClient(conn).Check(ctx, &health.HealthCheckRequest{})
					if err == nil && response.Status != health.HealthCheckResponse_SERVING {
						err = fmt.Errorf("health is not SERVING")
					}
					if closeErr := conn.Close(); err == nil {
						err = closeErr
					}
				}
				cancel()
				mu.Lock()
				requests++
				if err != nil {
					failures++
				}
				mu.Unlock()
				delay := 10*time.Second - time.Since(tick)
				if remaining := 45*time.Second - time.Since(start); delay > remaining {
					delay = remaining
				}
				if delay > 0 {
					time.Sleep(delay)
				}
			}
		}(worker)
	}
	wg.Wait()
	result := map[string]any{"requests": requests, "errors": failures, "durationSeconds": time.Since(start).Seconds(), "grpcGoVersion": grpc.Version, "workers": 2, "intervalMs": 10000}
	data, err := json.MarshalIndent(result, "", "  ")
	if err != nil {
		panic(err)
	}
	if err = os.WriteFile("/evidence/health.json.tmp", data, 0644); err != nil {
		panic(err)
	}
	if err = os.Rename("/evidence/health.json.tmp", "/evidence/health.json"); err != nil {
		panic(err)
	}
	fmt.Println(string(data))
	if failures != 0 {
		os.Exit(1)
	}
}
