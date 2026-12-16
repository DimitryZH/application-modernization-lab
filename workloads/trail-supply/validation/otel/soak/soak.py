"""Isolated B+E soak candidate; bounded Docker validation required before acceptance. Per-client monotonic clocks are duration authorities."""
if not __debug__:raise SystemExit('Acceptance assertions must remain enabled')
import argparse,ctypes,datetime,hashlib,json,os,pathlib,signal,statistics,subprocess,sys,time,traceback,uuid
from acceptance import validate_client, load_prepared
from cleanup import cleanup_resources
sys.stdout.reconfigure(encoding='utf-8');sys.stderr.reconfigure(encoding='utf-8')
H=pathlib.Path(__file__).resolve().parent
ROOT=H.parents[4]
WORKLOAD=H.parents[2]
sys.path.insert(0,str(H.parent))
from host_activity import wait_for_scout
PORTS={'currencyservice':7000,'paymentservice':50051}
class ApplicationFailure(Exception):pass
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
def save(path,value):
 tmp=path.with_suffix(path.suffix+'.tmp')
 with tmp.open('w',encoding='utf-8') as f:json.dump(value,f,indent=2);f.flush();os.fsync(f.fileno())
 tmp.replace(path)
def append(path,value):
 with path.open('a',encoding='utf-8') as f:f.write(json.dumps(value)+'\n');f.flush();os.fsync(f.fileno())
def cmd(argv,check=True,timeout=90):
 p=subprocess.run(argv,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',timeout=timeout)
 if check and p.returncode:raise RuntimeError(str(argv)+'\n'+p.stdout)
 return p
def inspect(name):return json.loads(cmd(['docker','inspect',name]).stdout)[0]
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def readrows(path):return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []
def power():
 class S(ctypes.Structure):_fields_=[('ACLineStatus',ctypes.c_byte),('BatteryFlag',ctypes.c_byte),('BatteryLifePercent',ctypes.c_byte),('SystemStatusFlag',ctypes.c_byte),('BatteryLifeTime',ctypes.c_ulong),('BatteryFullLifeTime',ctypes.c_ulong)]
 s=S()
 if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):raise RuntimeError('GetSystemPowerStatus failed')
 return {'ACLineStatus':s.ACLineStatus,'BatteryLifePercent':s.BatteryLifePercent}

def main():
 def interrupted(signum, frame):raise KeyboardInterrupt(f'Interrupted by signal {signum}')
 signal.signal(signal.SIGTERM,interrupted)
 if hasattr(signal,'SIGBREAK'):signal.signal(signal.SIGBREAK,interrupted)
 parser=argparse.ArgumentParser();parser.add_argument('--smoke',action='store_true');parser.add_argument('--approved-six-hour',action='store_true');parser.add_argument('--prepared-images',type=pathlib.Path);parser.add_argument('--smoke-interrupt-after',type=float);parser.add_argument('--smoke-kill-client-after',type=float);args=parser.parse_args()
 if not args.smoke and (args.smoke_interrupt_after is not None or args.smoke_kill_client_after is not None):parser.error('Fault injection requires --smoke')
 if not args.smoke and not args.approved_six_hour:parser.error('Owner approval required; pass --approved-six-hour only after approval')
 if not args.smoke and not args.prepared_images:parser.error('Six-hour run requires --prepared-images from a qualified smoke experiment.json')
 duration=65 if args.smoke else 21600
 run='aml-trail-repaired-'+('smoke-' if args.smoke else 'soak-')+uuid.uuid4().hex[:8]
 out=H.parent/'output'/run;out.mkdir(parents=True);owned=[];servers={};clients={};client_launch={};log_since={};events=[]
 network=False;sleep_active=False;status='INCOMPLETE';reason=None;host_start=None;all_clients_finished=None
 outcomes={};service_summary={};cleanup=[];collected=set();global_checks={};checks_frozen=False
 save(H.parent/'output'/'latest-soak-run.json',{'run':run,'path':str(out),'smoke':args.smoke})
 def frozen():
  for rel,v in identity['files'].items():
   if digest(ROOT/rel)!=v:raise RuntimeError('Source changed: '+rel)
  for rel,v in harness_hashes.items():
   if digest(H/rel)!=v:raise RuntimeError('Harness changed: '+rel)
  if cmd(['git','rev-parse','HEAD']).stdout.strip()!=identity['head']:raise RuntimeError('HEAD changed')
 def launch(name,image,dest,extra,entry=None):
  argv=['docker','run','-d','--name',name,'--label','aml.memory.run='+run,'--network',run,'--memory','128m','--memory-swap','128m','--cpus','0.2','--pids-limit','128','--log-opt','max-size=10m','--log-opt','max-file=1','--mount',f'type=bind,source={H},target=/diag,readonly','--mount',f'type=bind,source={dest},target=/evidence']
  if entry:argv+=['--entrypoint',entry]
  owned.append(name);cmd(argv+extra+[image] if entry is None else argv+[image]+extra)
 def collect_client(name,obj):
  dest,kind=clients[name]
  save(dest/'inspect-end.json',obj)
  (dest/'client.log').write_text(cmd(['docker','logs',name],False).stdout,encoding='utf-8')
  result=json.loads((dest/'client.json').read_text()) if (dest/'client.json').exists() else None
  points=readrows(dest/'client-progress.jsonl')
  verdict,checks=validate_client(kind,duration,obj,result,points)
  value={'kind':kind,'status':verdict,'checks':checks,'result':result,'exitCode':obj['State']['ExitCode'],'clockSource':result.get('clockSource') if result else None,'hostMonotonicElapsedAtCollectionSeconds':time.monotonic()-host_start if host_start else None,'checkpoints':len(points),'maxMonotonicCheckpointGapSeconds':max((b['elapsedSeconds']-a['elapsedSeconds'] for a,b in zip(points,points[1:])),default=0)}
  outcomes[name]=value;save(dest/'client-outcome.json',value);save(out/'client-outcomes.json',outcomes);collected.add(name)
 def observe():
  record={'at':now(),'hostMonotonicElapsedSeconds':time.monotonic()-host_start,'power':power(),'containers':{}}
  problems=[]
  for name in owned:
   obj=inspect(name);state=obj['State'];record['containers'][name]={'state':state,'restartCount':obj['RestartCount'],'image':obj['Image']}
   if state['OOMKilled'] or obj['RestartCount']:problems.append(name+' OOM/restart')
   if name not in clients:
    if not state['Running']:problems.append(name+' server exited')
   elif not state['Running'] and name not in collected:
    collect_client(name,obj)
    if state['ExitCode']!=0:problems.append(name+' client abnormal exit')
  append(out/'container-state.jsonl',record);events.append(record)
  if problems:raise ApplicationFailure('; '.join(problems))
  if record['power']['ACLineStatus']!=1:raise RuntimeError('AC power disconnected')
  frozen()
  for name in clients:
   if name not in collected and time.monotonic()-client_launch[name]>duration+max(60,duration*.1):raise TimeoutError('Client monotonic watchdog exceeded: '+name)
  save(out/'status.json',{'status':'RUNNING','scope':'short_validation' if args.smoke else 'six_hour_acceptance','run':run,'at':now(),'hostMonotonicElapsedSeconds':record['hostMonotonicElapsedSeconds'],'requestedClientDurationSeconds':duration,'requiredClients':4,'completedClients':len(collected)})
  for service,(name,dest) in servers.items():
   logs=cmd(['docker','logs','--since',log_since[service],name],False).stdout
   with (dest/'server.log').open('a',encoding='utf-8') as f:f.write(logs);f.flush();os.fsync(f.fileno())
   log_since[service]=record['at']
  print(now()+f' RUNNING; clients {len(collected)}/4; host monotonic {record["hostMonotonicElapsedSeconds"]:.1f}s',flush=True)
 try:
  head=cmd(['git','rev-parse','HEAD']).stdout.strip()
  if cmd(['git','status','--porcelain']).stdout.strip():raise RuntimeError('Clean committed checkout required')
  identity={'head':head,'files':{str(p.relative_to(ROOT)).replace('\\','/'):digest(p) for service in PORTS for p in (WORKLOAD/'src'/service).rglob('*') if p.is_file() and 'node_modules' not in p.parts}}
  files=['../host_activity.py','../test_host_activity.py','test_prepared.py','cleanup.py','test_cleanup.py','soak.py','acceptance.py','test_acceptance.py','client.cjs','preload.cjs','clock-step.cjs','go-probe/probe.go','go-probe/Dockerfile','go-probe/go.mod','go-probe/go.sum']
  harness_hashes={rel:digest(H/rel) for rel in files};frozen();checks_frozen=True
  save(out/'identity.json',identity);save(out/'harness-sha256.json',harness_hashes)
  p=power();save(out/'power-start.json',p)
  if p['ACLineStatus']!=1:raise RuntimeError('AC power required')
  if not ctypes.windll.kernel32.SetThreadExecutionState(0x80000001):raise RuntimeError('Sleep inhibition failed')
  sleep_active=True;save(out/'sleep-inhibition.json',{'at':now(),'active':True,'flags':'ES_CONTINUOUS|ES_SYSTEM_REQUIRED'})
  engine=json.loads(cmd(['docker','info','--format','{{json .}}']).stdout);save(out/'docker-info.json',engine)
  if engine['OSType']!='linux':raise RuntimeError('Linux engine required')
  if args.prepared_images:
   prepared=load_prepared(args.prepared_images,head,harness_hashes)
   images=prepared['images'];probe_image=prepared['probeImage']
  else:
   images={}
   for service in PORTS:
    tag=run+'-'+service
    cmd(['docker','build','--platform','linux/amd64','--build-arg','SOURCE_REVISION='+head,'-t',tag,str(WORKLOAD/'src'/service)],timeout=900)
    images[service]=json.loads(cmd(['docker','image','inspect',tag]).stdout)[0]['Id']
   probe_tag=run+'-probe'
   cmd(['docker','build','--platform','linux/amd64','--build-arg','SOURCE_REVISION='+head,'-t',probe_tag,str(H/'go-probe')],timeout=900)
   probe_image=json.loads(cmd(['docker','image','inspect',probe_tag]).stdout)[0]['Id']
  for image_id in [*images.values(),probe_image]:
   image=json.loads(cmd(['docker','image','inspect',image_id]).stdout)[0]
   if image['Os']!='linux' or image['Architecture']!='amd64' or image['Config'].get('Labels',{}).get('org.opencontainers.image.revision')!=head:raise RuntimeError('Image revision/platform mismatch')
  probe=json.loads(cmd(['docker','image','inspect',probe_image]).stdout)[0];save(out/'probe-image.json',probe)
  oldconfig={'sourceRevision':head,'harnessSha256':harness_hashes,'images':images,'environment':{'DISABLE_PROFILER':'1','OTEL_SDK_DISABLED':'false','ONLINE_SHOP_TELEMETRY_ENABLED':'true','OTEL_EXPORTER_OTLP_ENDPOINT':'http://127.0.0.1:1','NODE_OPTIONS':'--require=/diag/preload.cjs'}}
  for service,image in images.items():
   save(out/(service+'-image.json'),json.loads(cmd(['docker','image','inspect',image]).stdout)[0])
   for rel,v in identity['files'].items():
    if pathlib.Path(rel).parts[-2]==service and pathlib.Path(rel).name in ['server.js','telemetry.js','package-lock.json','money.js','proto.js','index.js','charge.js']:
     if cmd(['docker','run','--rm','--network','none','--entrypoint','sha256sum',image,'/usr/src/app/'+pathlib.Path(rel).name]).stdout.split()[0]!=v:raise RuntimeError('Image/source mismatch: '+rel)
  config={**oldconfig,'run':run,'durationSeconds':duration,'smoke':args.smoke,'scope':'short_validation' if args.smoke else 'six_hour_acceptance','probeImage':probe_image,'durationAuthority':'Each client monotonic elapsed: Go time.Since / Node process.hrtime.bigint. Independent host monotonic clock is only an orchestration watchdog. Never subtract UTC timestamps for duration decisions.','waitPolicy':'Wait for all four natural client exits; no cleanup based on wall-clock six-hour boundary','watchdogGraceSeconds':max(60,duration*.1),'rpcCountTolerance':'90%-110% of target cadence, plus 2 requests upper boundary allowance','smokeDateNowStepMs':3600000 if args.smoke else 0}
  save(out/'experiment.json',config)
  wait_for_scout(out/'host-activity.json');frozen()
  cmd(['docker','network','create','--internal','--label','aml.memory.run='+run,run]);network=True
  for service,port in PORTS.items():
   dest=out/'B'/service;dest.mkdir(parents=True);name=run+'-'+service
   env=['-e','PORT='+str(port)]+sum((['-e',k+'='+v] for k,v in oldconfig['environment'].items()),[])
   launch(name,images[service],dest,env);servers[service]=(name,dest)
  for service,(name,dest) in servers.items():
   for _ in range(30):
    if 'startup.diagnostic' in cmd(['docker','logs',name]).stdout:break
    time.sleep(1)
   else:raise RuntimeError('Startup diagnostic missing: '+name)
   save(dest/'inspect-start.json',inspect(name))
  host_start=time.monotonic();stamp=now();log_since={s:stamp for s in servers}
  save(out/'started.json',{'startedUtc':stamp,'pid':os.getpid(),'run':run,'requestedClientDurationSeconds':duration,'hostClock':'time.monotonic','durationAuthority':config['durationAuthority']})
  for service,(name,dest) in servers.items():
   for kind,entry,image,extra in [('health','/probe-client',probe_image,[name,str(PORTS[service]),'B',str(duration),service]),('business','node',images[service],(['--require','/diag/clock-step.cjs'] if args.smoke else [])+['/diag/client.cjs',name,str(PORTS[service]),'E',str(duration),service])]:
    q=dest/kind;q.mkdir();cname=name+'-'+kind;client_launch[cname]=time.monotonic()
    launch(cname,image,q,extra,entry);clients[cname]=(q,kind)
  injected=False
  while len(collected)<4:
   elapsed=time.monotonic()-host_start
   if args.smoke_interrupt_after is not None and elapsed>=args.smoke_interrupt_after:raise KeyboardInterrupt('Bounded interruption test')
   if args.smoke_kill_client_after is not None and elapsed>=args.smoke_kill_client_after and not injected:
    cmd(['docker','kill',next(n for n,(_,kind) in clients.items() if kind=='business')]);injected=True
   observe()
   if len(collected)<4:time.sleep(30)
  all_clients_finished=time.monotonic();save(out/'all-clients-finished.json',{'at':now(),'hostMonotonicElapsedSeconds':all_clients_finished-host_start,'requiredClients':4,'collectedClients':len(collected)})
  frozen()
  status='PASS' if all(x['status']=='PASS' for x in outcomes.values()) else 'FAIL' if any(x['status']=='FAIL' for x in outcomes.values()) else 'INCOMPLETE'
 except BaseException as e:
  status='FAIL' if isinstance(e,ApplicationFailure) else 'INCOMPLETE';reason=traceback.format_exc()
  (out/'failure.txt').write_text(reason,encoding='utf-8');print(reason,flush=True)
 finally:
  # Collect evidence before stopping anything, even on an incomplete/failed run.
  for name,(dest,kind) in clients.items():
   if name not in collected:
    try:collect_client(name,inspect(name))
    except BaseException as e:outcomes[name]={'status':'INCOMPLETE','evidenceError':str(e)}
  for service,(name,dest) in servers.items():
   try:
    obj=inspect(name)
    if obj['State']['Running']:cmd(['docker','kill','--signal','USR2',name],False);time.sleep(.2)
    obj=inspect(name);save(dest/'inspect-end.json',obj)
    rows=readrows(dest/'samples.jsonl');rss=[r['memory']['rss']/1048576 for r in rows];gaps=[b['uptime']-a['uptime'] for a,b in zip(rows,rows[1:])]
    early=[r['memory']['rss']/1048576 for r in rows if 600<=r['uptime']<3600];late=[r['memory']['rss']/1048576 for r in rows if r['uptime']>=rows[-1]['uptime']-3600]
    drift=statistics.mean(late)-statistics.mean(early) if early and late else None
    checks={'serverRunningBeforeCleanup':obj['State']['Running'],'noOOM':not obj['State']['OOMKilled'] and all('oom_kill 0' in r['cgroupEvents'] and '\noom 0' in r['cgroupEvents'] for r in rows),'noRestart':obj['RestartCount']==0 and all(v['containers'][name]['restartCount']==0 for v in events),'sessionBound':max(r['http2']['maxActive'] for r in rows)<=32,'monotonicSampleContinuity':bool(gaps) and all(0<=g<=90 for g in gaps),'durationCoverage':rows[-1]['uptime']-rows[0]['uptime']>=duration-.01,'rssLateGrowth':args.smoke or (drift is not None and drift<=16)}
    service_summary[service]={'checks':checks,'samples':len(rows),'serverMonotonicSpanSeconds':rows[-1]['uptime']-rows[0]['uptime'],'rssMinMaxLastMiB':[min(rss),max(rss),rss[-1]],'lateMeanGrowthMiB':drift,'maxMonotonicSampleGapSeconds':max(gaps,default=0),'maxActiveSessions':max(r['http2']['maxActive'] for r in rows),'http2Last':rows[-1]['http2'],'cgroupPeakBytes':max(int(r['cgroupCurrent']) for r in rows),'cgroupEventsLast':rows[-1]['cgroupEvents'],'stateBeforeCleanup':obj['State'],'restartCount':obj['RestartCount']}
    if not all(checks.values()) and status=='PASS':status='FAIL'
   except BaseException as e:
    service_summary[service]={'evidenceError':str(e)}
    if status=='PASS':status='INCOMPLETE'
  global_checks={'fourFinalOutcomes':len(outcomes)==4 and all(x.get('result') is not None for x in outcomes.values()),'allClientsNaturallyCompleted':len(collected)==4 and all(x.get('checks',{}).get('normalExit',False) for x in outcomes.values()),'bothServerSummaries':len(service_summary)==2,'sourceAndHarnessFixed':False}
  try:
   if checks_frozen:frozen();global_checks['sourceAndHarnessFixed']=True
  except BaseException as e:reason=(reason or '')+'\n'+str(e)
  if not all(global_checks.values()) and status=='PASS':status='INCOMPLETE'
  # Persist pre-cleanup result so an interruption during cleanup cannot erase outcomes.
  summary={'status':status,'run':run,'scope':'short_validation' if args.smoke else 'six_hour_acceptance','requestedClientDurationSeconds':duration,'hostMonotonicElapsedSeconds':time.monotonic()-host_start if host_start else None,'hostMonotonicUntilAllClientsFinishedSeconds':all_clients_finished-host_start if all_clients_finished else None,'globalChecks':global_checks,'clients':outcomes,'services':service_summary,'reason':reason,'currencyExactness':'Exact USD 10 to EUR 8.845643521 checked by business client; broader boundary matrix required separately','clockLimitation':'Monotonic values from different OS domains are not directly comparable; each client validates its own elapsed runtime. UTC is correlation only.'}
  save(out/'summary.json',summary)
  cleanup=cleanup_resources(owned,run if network else None,cmd,inspect,save,out)
  save(out/'cleanup.json',cleanup)
  if any(x.get('errors') or x.get('removeExitCode',0)!=0 or x.get('stopExitCode',0)!=0 for x in cleanup) and status=='PASS':status='INCOMPLETE'
  if sleep_active:
   released=bool(ctypes.windll.kernel32.SetThreadExecutionState(0x80000000));save(out/'sleep-released.json',{'at':now(),'released':released})
   if not released and status=='PASS':status='INCOMPLETE'
  summary['status']=status;summary['cleanupRecorded']=True;save(out/'summary.json',summary)
  save(out/'completion.json',{'status':status,'run':run,'endedUtc':now(),'scope':summary['scope'],'fullSixHourAcceptance':status=='PASS' and duration==21600 and all(global_checks.values()),'allRequiredClientsCompletedNormally':global_checks['allClientsNaturallyCompleted'],'summaryFile':'summary.json','cleanupRecorded':True})
  save(out/'status.json',{'status':status,'at':now(),'run':run,'scope':summary['scope']})
  print('Completed: '+status+' '+str(out),flush=True)
 return 0 if status=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
