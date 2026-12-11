import {test} from 'node:test';
import assert from 'node:assert/strict';
import {recoveryCommand} from '../src/recovery.mjs';
import {isPrivateRoute,requiresAdmin} from '../src/clerk-auth.mjs';

const input={jobId:'3e5cd51a-bee3-44bb-acb3-afb2cf1c95da',sourceId:'wrap-f6cb655eecd44cc685f27e7f9b54ff72',apply:false};
test('saved-data recovery uses exact arguments and cannot select another account',()=>{
 assert.deepEqual(recoveryCommand(input),['python3','-m','baglore','recover-wrap','--job',input.jobId,'--source',input.sourceId]);
 assert.equal(recoveryCommand({...input,apply:true}).at(-1),'--apply');
 for(const bad of [{...input,owner:'user_Other'},{...input,jobId:'../../private'},{...input,sourceId:'wrap-x; env'},{...input,apply:'true'},null]){
  assert.throws(()=>recoveryCommand(bad));
 }
});
test('the external recovery route always requires verified administrator access',()=>{
 assert.equal(isPrivateRoute('/__ops/recover'),true);
 assert.equal(requiresAdmin('/__ops/recover','POST'),true);
 assert.equal(requiresAdmin('/__ops/recover','GET'),true);
});
