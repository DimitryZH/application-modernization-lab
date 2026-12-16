"use strict";
const fs=require('fs');
const grpc=require('/usr/src/app/node_modules/@grpc/grpc-js');
const loader=require('/usr/src/app/node_modules/@grpc/proto-loader');
const [host,port,scenario,durationText,service]=process.argv.slice(2);
const duration=Number(durationText)*1000;
const health=grpc.loadPackageDefinition(loader.loadSync('/usr/src/app/proto/grpc/health/v1/health.proto',{enums:String})).grpc.health.v1.Health;
const shop=grpc.loadPackageDefinition(loader.loadSync('/usr/src/app/proto/demo.proto',{keepCase:true,longs:String,enums:String,defaults:true})).hipstershop;
const address=host+':'+port;
function create(){return new (scenario==='E' ? shop[service==='currencyservice'?'CurrencyService':'PaymentService']:health)(address,grpc.credentials.createInsecure());}
const start=process.hrtime.bigint();const elapsedMs=()=>Number(process.hrtime.bigint()-start)/1e6;let requests=0,errors=0,validated=0;const codes={};let maxRss=0;
const persistent=(scenario==='C'||scenario==='E')?create():null;
function call(client,method,input){return new Promise(resolve=>{let timer;const request=client[method](input,(err,res)=>{clearTimeout(timer);requests++;if(err){errors++;codes[err.code]=(codes[err.code]||0)+1;}else if(scenario==='E'){if(service==='currencyservice'?res.currency_code==='EUR'&&res.units==='8'&&res.nanos===845643521:typeof res.transaction_id==='string'&&res.transaction_id.length===36)validated++;else{errors++;codes.invalidResponse=(codes.invalidResponse||0)+1;}}resolve();});timer=setTimeout(()=>request.cancel(),3000);});}
function checkpoint(){
 const row={at:new Date().toISOString(),elapsedSeconds:(elapsedMs())/1000,requests,errors,validated,codes:{...codes}};
 const fd=fs.openSync('/evidence/client-progress.jsonl','a');try{fs.writeSync(fd,JSON.stringify(row)+'\n');fs.fsyncSync(fd);}finally{fs.closeSync(fd);}
}
const heartbeat=setInterval(checkpoint,30000);checkpoint();
async function main(){
  // Two native-like probe workers, staggered by 5s; at most two in flight.
  const workers=scenario==='B'||scenario==='C'?2:1;
  const interval=scenario==='D'?50:scenario==='E'?100:10000;
  await Promise.all(Array.from({length:workers},async(_,worker)=>{
    if(worker)await new Promise(r=>setTimeout(r,5000));
    while(elapsedMs()<duration){
      const tick=elapsedMs();const client=persistent||create();
      try{
        if(scenario==='E'){
          if(service==='currencyservice')await call(client,'convert',{from:{currency_code:'USD',units:'10',nanos:0},to_code:'EUR'});
          else await call(client,'charge',{amount:{currency_code:'USD',units:'10',nanos:0},credit_card:{credit_card_number:'4111111111111111',credit_card_cvv:123,credit_card_expiration_year:2099,credit_card_expiration_month:12}});
        }else await call(client,'check',{service:''});
      }finally{if(!persistent)client.close();}
      maxRss=Math.max(maxRss,process.memoryUsage().rss);
      await new Promise(r=>setTimeout(r,Math.max(0,Math.min(interval-(elapsedMs()-tick),duration-(elapsedMs())))));
    }
  }));
  clearInterval(heartbeat);checkpoint();if(persistent)persistent.close();
  const result={scenario,service,durationSeconds:(elapsedMs())/1000,requests,errors,validated,codes,maxClientRss:maxRss,concurrencyBound:workers,intervalMs:interval};
  result.clockSource='process.hrtime.bigint';result.expectedDurationSeconds=Number(durationText);const fd=fs.openSync('/evidence/client.json.tmp','w');try{fs.writeSync(fd,JSON.stringify(result,null,2));fs.fsyncSync(fd);}finally{fs.closeSync(fd);}fs.renameSync('/evidence/client.json.tmp','/evidence/client.json');console.log(JSON.stringify(result));
}
main().catch(e=>{console.error(e);process.exitCode=1;});
