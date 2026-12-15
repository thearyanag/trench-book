import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const web=new URL('../../../web/',import.meta.url);
const head=readFileSync(new URL('index.html',web),'utf8').split('</head>')[0];
const meta=new Map([...head.matchAll(/<meta (?:property|name)="([^"]+)" content="([^"]+)"/g)]
 .map(([,name,value])=>[name,value]));

test('Open Graph and X share one public image and matching yearbook copy before JavaScript runs',()=>{
 assert.equal(meta.get('twitter:card'),'summary_large_image');
 for(const key of ['title','description','image','image:alt']){
  assert.ok(meta.get('og:'+key));
  assert.equal(meta.get('twitter:'+key),meta.get('og:'+key));
 }
 assert.equal(meta.get('og:title'),head.match(/<title>([^<]+)<\/title>/)[1]);
 assert.equal(meta.get('og:description'),meta.get('description'));
 assert.equal(meta.get('og:url'),'https://trenchbook.fun/');
 assert.equal(meta.get('og:image:type'),'image/jpeg');
 const image=new URL(meta.get('og:image'));
 assert.equal(image.origin,'https://trenchbook.fun');
 assert.match(image.pathname,/^\/assets\/social\/[\w-]+\.jpg$/);
 const file=readFileSync(new URL(image.pathname.slice(1),web));
 assert.equal(file.readUInt16BE(0),0xffd8);
 const worker=readFileSync(new URL('../src/index.ts',import.meta.url),'utf8');
 assert.ok(worker.includes(`../../../web${image.pathname}?inline`),'Worker must bundle the advertised JPEG');
 assert.ok(worker.includes(`'${image.pathname}'`),'Worker must serve the advertised path');
});
