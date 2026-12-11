import {test} from 'node:test';
import assert from 'node:assert/strict';
import {VERSION_LABEL,containerReleaseLabels,reconcileContainerImage} from '../src/container-lifecycle.mjs';

function fixture({running=true, current='old-image', health={activeJobs:false}, status=200}={}) {
  const vm={running,images:{base:'new-image'},destroyed:0,healthChecks:0,
    info:{image:current,labels:{}},
    inspect:async()=>vm.info,
    getTcpPort:()=>({fetch:async()=>{vm.healthChecks++;return Response.json(health,{status});}}),
    destroy:async()=>{vm.destroyed++;vm.running=false;},
  };
  return vm;
}

test('only an outdated, confirmed idle VM is replaced',async()=>{
  const vm=fixture();const result=await reconcileContainerImage(vm,8080);
  assert.equal(result.replaced,true);assert.equal(vm.destroyed,1);assert.equal(vm.running,false);
});

test('current images and known release labels do not restart healthy VMs',async()=>{
  const current=fixture({current:'new-image'});
  assert.equal((await reconcileContainerImage(current,8080)).replaced,false);
  assert.equal(current.healthChecks,0);assert.equal(current.destroyed,0);
  const labeled=fixture();
  const stopped=fixture({running:false});
  labeled.info.labels['trenchbook-image']=(await reconcileContainerImage(stopped,8080)).label;
  assert.equal((await reconcileContainerImage(labeled,8080)).replaced,false);
  assert.equal(labeled.destroyed,0);
});

test('active or unknown job state preserves the previous VM',async()=>{
  for (const health of [{activeJobs:true},{}, {activeJobs:'false'}]) {
    const vm=fixture({health});const result=await reconcileContainerImage(vm,8080);
    assert.equal(result.deferred,true);assert.equal(vm.destroyed,0);assert.equal(vm.running,true);
  }
});

test('an unhealthy backend is never destroyed without confirming job state',async()=>{
  const vm=fixture({status:503});
  await assert.rejects(reconcileContainerImage(vm,8080),/Cannot safely check/);
  assert.equal(vm.destroyed,0);
});

test('a stopped VM can start the selected release without inspecting a previous VM',async()=>{
  const vm=fixture({running:false});
  vm.inspect=()=>{throw Error('No previous VM');};
  const result=await reconcileContainerImage(vm,8080);
  assert.equal(result.replaced,false);assert.equal(vm.destroyed,0);
  assert.match(result.label,/^[a-f0-9]{32}$/);
});

test('a new Worker version replaces an idle VM even if image references match',async()=>{
  const vm=fixture({current:'new-image'});
  vm.info.labels[VERSION_LABEL]='previous-worker-version';
  const result=await reconcileContainerImage(vm,8080,'current-worker-version');
  assert.equal(result.replaced,true);assert.equal(vm.destroyed,1);
  const current=fixture({current:'new-image'});
  current.info.labels=containerReleaseLabels(await reconcileContainerImage(fixture({running:false}),8080,'current-worker-version'));
  assert.equal((await reconcileContainerImage(current,8080,'current-worker-version')).replaced,false);
  assert.equal(current.healthChecks,0);
});

test('a new Worker version still preserves active jobs',async()=>{
  const vm=fixture({current:'new-image',health:{activeJobs:true}});
  vm.info.labels[VERSION_LABEL]='previous-worker-version';
  const result=await reconcileContainerImage(vm,8080,'current-worker-version');
  assert.equal(result.deferred,true);assert.equal(vm.destroyed,0);
});

test('a matching Worker label cannot hide a stale image map during a deferred update',async()=>{
  const previous=fixture({running:false});previous.images.base='old-image';
  // The old coordinator can receive the new Worker's release header before its own code updates.
  const oldLabels=containerReleaseLabels(await reconcileContainerImage(previous,8080,'current-worker-version'));
  for(const health of [{activeJobs:false},{activeJobs:true},{},{activeJobs:'false'}]){
    const vm=fixture({health});vm.info.labels={...oldLabels};
    const result=await reconcileContainerImage(vm,8080,'current-worker-version');
    assert.equal(vm.healthChecks,1);
    assert.equal(result.replaced,health.activeJobs===false);
    assert.equal(vm.destroyed,health.activeJobs===false?1:0);
    assert.equal(result.deferred,health.activeJobs!==false);
  }
});

test('release labels fit native container byte limits, including full Worker UUIDs',async()=>{
 const image=await reconcileContainerImage(fixture({running:false}),8080,'9e0356e1-a476-433d-8291-f2ffff6d7c27');
 const labels=containerReleaseLabels(image);
 assert.equal(Object.keys(labels).length,2);
 for(const [key,value] of Object.entries(labels)){
  assert.ok(Buffer.byteLength(key)<=16,'native label names have a 16-byte limit');
  assert.ok(Buffer.byteLength(value)<=32,'release label values stay within 32 bytes');
 }
 assert.match(labels[VERSION_LABEL],/^[a-f0-9]{32}$/);
});
