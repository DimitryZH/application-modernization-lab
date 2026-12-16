import copy,unittest
from acceptance import validate_client

class AcceptanceTests(unittest.TestCase):
 def setUp(self):
  self.state={'State':{'Running':False,'ExitCode':0,'OOMKilled':False},'RestartCount':0}
  self.result={'clockSource':'process.hrtime.bigint','expectedDurationSeconds':65,'durationSeconds':65.01,'intervalMs':100,'concurrencyBound':1,'requests':650,'validated':650,'errors':0,'codes':{}}
  self.points=[{'elapsedSeconds':x,'requests':650 if x==65 else 0,'validated':650 if x==65 else 0,'errors':0,'at':stamp} for x,stamp in [(0,'2100-01-01'),(30,'1900-01-01'),(60,'2200-01-01'),(65,'1800-01-01')]]
 def test_utc_is_not_duration_oracle(self):self.assertEqual(validate_client('business',65,self.state,self.result,self.points)[0],'PASS')
 def test_missing_result_is_incomplete(self):self.assertEqual(validate_client('business',65,self.state,None,self.points)[0],'INCOMPLETE')
 def test_bad_outcomes_fail(self):
  for field,value in [('durationSeconds',5),('requests',1),('errors',1),('validated',0),('clockSource','Date.now')]:
   with self.subTest(field=field):
    r=copy.deepcopy(self.result);r[field]=value;self.assertEqual(validate_client('business',65,self.state,r,self.points)[0],'FAIL')
 def test_abnormal_exit_fails(self):
  self.state['State']['ExitCode']=1;self.assertEqual(validate_client('business',65,self.state,self.result,self.points)[0],'FAIL')
 def test_missing_checkpoint_fails(self):self.assertEqual(validate_client('business',65,self.state,self.result,self.points[:1])[0],'FAIL')
if __name__=='__main__':unittest.main()
