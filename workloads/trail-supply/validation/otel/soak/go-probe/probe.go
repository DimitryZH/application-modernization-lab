package main

import (
 "context"
 "encoding/json"
 "fmt"
 "os"
 "runtime"
 "strconv"
 "sync"
 "time"
 "google.golang.org/grpc"
 "google.golang.org/grpc/credentials/insecure"
 health "google.golang.org/grpc/health/grpc_health_v1"
 "google.golang.org/grpc/status"
)

func main() {
 host,port,scenario,service:=os.Args[1],os.Args[2],os.Args[3],os.Args[5]
 seconds,_:=strconv.Atoi(os.Args[4]);duration:=time.Duration(seconds)*time.Second
 start:=time.Now();address:=host+":"+port
 interval:=10*time.Second;if scenario=="D" {interval=50*time.Millisecond}
 workers:=1;if scenario=="B"||scenario=="C" {workers=2}
 var mu sync.Mutex;requests,errors:=0,0;codes:=map[string]int{}
 dial:=func(ctx context.Context)(*grpc.ClientConn,error){return grpc.DialContext(ctx,address,grpc.WithBlock(),grpc.WithTransportCredentials(insecure.NewCredentials()),grpc.WithUserAgent("kube-probe/local-diagnostic"))}
 var shared *grpc.ClientConn
 if scenario=="C" {ctx,cancel:=context.WithTimeout(context.Background(),3*time.Second);var err error;shared,err=dial(ctx);cancel();if err!=nil{panic(err)};defer shared.Close()}
 done:=make(chan struct{})
 checkpoint:=func(){mu.Lock();defer mu.Unlock();row:=map[string]any{"at":time.Now().UTC().Format(time.RFC3339Nano),"elapsedSeconds":time.Since(start).Seconds(),"requests":requests,"errors":errors,"validated":requests-errors,"codes":codes};data,_:=json.Marshal(row);f,err:=os.OpenFile("/evidence/client-progress.jsonl",os.O_CREATE|os.O_WRONLY|os.O_APPEND,0644);if err!=nil{panic(err)};defer f.Close();if _,err=f.Write(append(data,'\n'));err!=nil{panic(err)};if err=f.Sync();err!=nil{panic(err)}}
 checkpoint()
 go func(){ticker:=time.NewTicker(30*time.Second);defer ticker.Stop();for{select{case <-ticker.C:checkpoint();case <-done:return}}}()
 var wg sync.WaitGroup
 for worker:=0;worker<workers;worker++ {wg.Add(1);go func(worker int){defer wg.Done();if worker>0{time.Sleep(5*time.Second)}
  for time.Since(start)<duration {
   tick:=time.Now();ctx,cancel:=context.WithTimeout(context.Background(),3*time.Second)
   conn:=shared;var err error;if conn==nil{conn,err=dial(ctx)}
   if err==nil{var response *health.HealthCheckResponse;response,err=health.NewHealthClient(conn).Check(ctx,&health.HealthCheckRequest{});if err==nil&&response.Status!=health.HealthCheckResponse_SERVING{err=fmt.Errorf("not SERVING")}}
   if shared==nil&&conn!=nil{conn.Close()};cancel()
   mu.Lock();requests++;if err!=nil{errors++;codes[status.Code(err).String()]++};mu.Unlock()
   delay:=interval-time.Since(tick);remaining:=duration-time.Since(start);if delay>remaining{delay=remaining};if delay>0{time.Sleep(delay)}
  }
 }(worker)};wg.Wait();close(done);checkpoint()
 result:=map[string]any{"scenario":scenario,"service":service,"durationSeconds":time.Since(start).Seconds(),"requests":requests,"errors":errors,"validated":requests-errors,"codes":codes,"concurrencyBound":workers,"intervalMs":interval.Milliseconds(),"grpcGoVersion":grpc.Version,"goVersion":runtime.Version(),"client":"Go DialContext/Check/Close","clockSource":"Go time.Since monotonic","expectedDurationSeconds":seconds}
 data,_:=json.MarshalIndent(result,"","  ");f,err:=os.OpenFile("/evidence/client.json.tmp",os.O_CREATE|os.O_WRONLY|os.O_TRUNC,0644);if err!=nil{panic(err)};if _,err=f.Write(data);err!=nil{panic(err)};if err=f.Sync();err!=nil{panic(err)};if err=f.Close();err!=nil{panic(err)};if err=os.Rename("/evidence/client.json.tmp","/evidence/client.json");err!=nil{panic(err)};fmt.Println(string(data))
}
