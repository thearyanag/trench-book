import {test} from 'node:test';
import assert from 'node:assert/strict';
import {frameTiming} from '../scripts/video/timing.mjs';

test('held frames preserve chapter starts and the last three ticks of the recap',()=>{
 const scene=(frames,samples)=>({chapter:{frames},samples});
 assert.deepEqual(frameTiming([scene(168,49),scene(195,49)]),
  {tail:3,count:101,pts:'PTS+gte(N,49)*119+gte(N,98)*143'});
 assert.deepEqual(frameTiming([scene(168,1),scene(195,1)]),
  {tail:3,count:5,pts:'PTS+gte(N,1)*167+gte(N,2)*191'});
 assert.deepEqual(frameTiming([scene(168,168),scene(195,194)]),{tail:1,count:363,pts:'PTS'});
 assert.deepEqual(frameTiming([scene(168,168)]),{tail:0,count:168,pts:'PTS'});
 assert.throws(()=>frameTiming([scene(3,4)]));
});
