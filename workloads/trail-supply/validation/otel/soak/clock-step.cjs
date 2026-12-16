// Smoke-only regression: a wall-clock step must not terminate the workload.
const fs=require('fs');
const original=Date.now;
setTimeout(()=>{
 Date.now=()=>original()+3600000;
 fs.writeFileSync('/evidence/clock-step.json',JSON.stringify({at:new Date().toISOString(),injectedDateNowOffsetMs:3600000}));
},15000).unref();
