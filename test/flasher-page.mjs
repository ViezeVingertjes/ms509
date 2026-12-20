import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const html=readFileSync('docs/index.html','utf8')
const manifest=JSON.parse(readFileSync('docs/versions.json'))
const current=manifest.images.find(i=>i.default)
assert.deepEqual(manifest.images.filter(i=>i.default),[current])
assert.equal(current.status,'stable')
assert.ok(manifest.images.every(i=>i.status==='stable'))
assert.equal(current.id,'2.0.1')
assert.equal(current.release,'v'+current.version)
const candidate={...current,id:'local-test',release:null,status:'test',default:false}
manifest.images.push(candidate)
// Advance the helper polling interval without waiting for wall-clock time.
const schedule=globalThis.setTimeout
globalThis.setTimeout=(fn,ms)=>ms===300?setImmediate(fn):schedule(fn,ms).unref()
globalThis.location={hostname:'127.0.0.1'}
globalThis.window={addEventListener(){},scrollTo(){}}
globalThis.Option=class {constructor(text,value,defaultSelected){Object.assign(this,{textContent:text,value,defaultSelected})}}
class Element{
 classList={add(){},remove(){},toggle(){}}
 children=[]
 textContent=''
 add(option){this.children.push(option);if(option.defaultSelected){this.value=option.value;this.selectedOptions=[option]}}
 append(node){this.children.push(node);this.lastElementChild=node}
 replaceChildren(){this.children=[]}
 focus(){}
 scrollIntoView(){}
 removeAttribute(){}
}
for(const mode of ['confirm','decline','mismatch','cancel','fallback']){
 const e=Object.fromEntries([...html.matchAll(/id="(.*?)"/g)].map(([,id])=>[id,new Element()]))
 globalThis.document={body:new Element(),documentElement:{dataset:{native:'linux'}},getElementById:id=>e[id],addEventListener(){},createElement:()=>new Element()}
 const sent=[]
 let states=[{phase:'identify',needsConfirmation:true,count:0},{phase:'transfer',programming:true,count:1},{phase:'done',count:954,build:current.build,verified:mode==='fallback'?null:mode!=='mismatch'}]
 if(mode==='decline')states=[{phase:'prompt',build:current.build,count:0},{phase:'failed',declined:true,count:0,message:'Declined on the scanner. Nothing was erased.'}]
 globalThis.fetch=async(path,options)=>{
  if(options.method==='POST'){sent.push(path);return new Response(null,{status:202})}
  if(path==='progress')return Response.json(states.shift())
  if(path==='versions.json')return Response.json(manifest)
  return new Response(readFileSync('docs/'+path))
 }
 await import(process.cwd()+'/docs/app.mjs?mode='+mode)
 assert.ok(e.image.children.find(x=>x.value===candidate.id))
 assert.equal(e.hash.textContent,current.sha256)
 assert.equal(e.digest.open,false)
 assert.equal(e.release.hidden,false)
 let copied
 Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async value=>{copied=value}}})
 await e.copy.onclick()
 assert.equal(copied,current.sha256)
 assert.equal(e.copy.textContent,'Copied')
 const published=manifest.images.find(i=>i.id==='1.9.0')
 for(const entry of [candidate,published,current]){
  e.image.selectedOptions=[e.image.children.find(option=>option.value===entry.id)]
  e.image.value=entry.id
  e.digest.open=true
  await e.image.onchange()
  assert.equal(e.digest.open,false)
  assert.equal(e.hash.textContent,entry.sha256)
  assert.equal(e.release.hidden,!entry.release)
  if(entry.release)assert.ok(e.release.href.endsWith('/tag/'+entry.release))
  assert.equal(e.copy.textContent,'Copy hash')
 }
 e.confirm.checked=true
 e.confirm.onchange()
 const run=e.flash.onclick()
 for(let i=0;i<20&&e.manual.hidden!==false&&!e.phase.textContent.includes('Press ENTER');i++){
  await new Promise(resolve=>setImmediate(resolve))
 }
 if(mode==='decline'){
  assert.match(e.phase.textContent,/Press ENTER/)
 }else{
  assert.equal(e.proceed.disabled,true)
  assert.match(e.status.textContent,/No reply/)
  assert.deepEqual(sent,[current.id])
  if(mode==='cancel')e.cancel.onclick()
  else{e.chip.checked=true;e.chip.onchange();e.proceed.onclick()}
 }
 await run
 if(mode==='confirm')assert.match(e.status.textContent,/Verified:/)
 if(mode==='decline')assert.match(e.phase.textContent,/Declined/)
 if(mode==='fallback'){
  assert.equal(e.retryCheck.hidden,false)
  assert.equal(e.verifyCommand.textContent,'python3 flash_linux.py --verify-installed '+current.version)
  assert.match(e.status.textContent,/Checksum unavailable/)
 }
 if(mode==='mismatch')assert.equal(e.steps.children.length,5)
 assert.deepEqual(sent,['decline','cancel'].includes(mode)?[current.id]:[current.id,'confirm'])
 console.log(mode,e.status.textContent)
}
