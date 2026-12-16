import {test} from 'node:test';
import assert from 'node:assert/strict';
import {recapCaption,xIntent,copyRecap} from '../web/share-x.js';

const cover={kind:'cover'};
const hold={kind:'conviction',token:{label:'$META'},values:{holding_seconds_in_period:8225936}};
const call={kind:'best-call',token:{label:'$X7'},values:{peak:11.847,quote:'@private $1,000'}};

test('X opens a single editable draft with the same title and selected facts as the recap',()=>{
 const text=recapCaption([cover,hold,call],{swaps:99,activeDays:38});
 const url=new URL(xIntent(text));
 assert.equal(url.origin+url.pathname,'https://x.com/intent/tweet');
 assert.deepEqual([...url.searchParams.keys()],['text']);
 assert.equal(url.searchParams.get('text'),text);
 assert.match(text,/The Believer/);
 assert.match(text,/held \$META for 95 days/);
 assert.match(text,/\$X7 hit 11\.85× after my call/);
 assert.doesNotMatch(text,/private|1,000|profit|return|\/watch/);
 assert.ok(text.endsWith('https://trenchbook.fun'));
 assert.doesNotMatch(recapCaption([cover,hold]),/X7|11\.85/);
 assert.doesNotMatch(recapCaption([cover,call]),/META|Believer/);
});

test('only safe cashtags and validated numbers appear in captions',()=>{
 for(const label of ['@friend','$1,000','$123','$FOO\nhttps://example.org','$ABC&via=bad','x'.repeat(45)]){
  const text=recapCaption([cover,{...call,token:{label}}],{positions:2168,tokens:1479});
  assert.ok(!text.includes(label));
  assert.match(text,/2,168 positions. 1,479 tokens/);
 }
 assert.doesNotMatch(recapCaption([cover],{swaps:'@bad',activeDays:-1}),/@bad|NaN|undefined|On Record/);
 assert.doesNotMatch(recapCaption([cover,{...call,values:{peak:Infinity}}]),/Infinity/);
 assert.ok(recapCaption([cover,hold,call]).length<250);
});

test('clipboard write begins on the click stack with the PNG alone and handles rejection',async t=>{
 const previous=Object.getOwnPropertyDescriptor(globalThis,'ClipboardItem');
 const clipboard=Object.getOwnPropertyDescriptor(navigator,'clipboard');
 const restore=(target,key,desc)=>desc?Object.defineProperty(target,key,desc):Reflect.deleteProperty(target,key);
 t.after(()=>{restore(globalThis,'ClipboardItem',previous);restore(navigator,'clipboard',clipboard)});
 class Item {constructor(data){this.data=data}}
 Object.defineProperty(globalThis,'ClipboardItem',{configurable:true,value:Item});
 let writes=[];
 const file=new File(['png'],'recap.png',{type:'image/png'});
 Object.defineProperty(navigator,'clipboard',{configurable:true,value:{write:items=>writes.push(...items)}});
 const result=copyRecap(file);
 assert.deepEqual(writes.map(i=>i.data),[{'image/png':file}]);
 assert.equal(await result,true);
 navigator.clipboard.write=async()=>{throw new Error('denied')};
 assert.equal(await copyRecap(file),false);
 Object.defineProperty(navigator,'clipboard',{configurable:true,value:undefined});
 assert.equal(await copyRecap(file),false);
});
