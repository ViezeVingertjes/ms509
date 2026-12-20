import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const html=readFileSync('docs/index.html','utf8')
const manifest=JSON.parse(readFileSync('docs/versions.json'))
const current=manifest.images.find(i=>i.checksum)
for(const entry of manifest.images)entry.default=entry===current
manifest.images.push({...current,id:'local-test',status:'test',default:false})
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
for(const mode of ['confirm','decline','mismatch','cancel']){
 const e=Object.fromEntries([...html.matchAll(/id="(.*?)"/g)].map(([,id])=>[id,new Element()]))
 globalThis.document={body:new Element(),documentElement:{dataset:{native:'linux'}},getElementById:id=>e[id],addEventListener(){},createElement:()=>new Element()}
 const sent=[]
 let states=[{phase:'identify',needsConfirmation:true,count:0},{phase:'transfer',programming:true,count:1},{phase:'done',count:954,build:current.build,verified:mode!=='mismatch'}]
 if(mode==='decline')states=[{phase:'prompt',build:current.build,count:0},{phase:'failed',declined:true,count:0,message:'Declined on the scanner. Nothing was erased.'}]
 globalThis.fetch=async(path,options)=>{
  if(options.method==='POST'){sent.push(path);return new Response(null,{status:202})}
  if(path==='progress')return Response.json(states.shift())
  if(path==='versions.json')return Response.json(manifest)
  return new Response(readFileSync('docs/'+path))
 }
 await import(process.cwd()+'/docs/app.mjs?mode='+mode)
 assert.ok(e.image.children.find(x=>x.value==='local-test'))
 assert.equal(e.hash.title,current.sha256)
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
 if(mode==='mismatch')assert.equal(e.steps.children.length,5)
 assert.deepEqual(sent,['decline','cancel'].includes(mode)?[current.id]:[current.id,'confirm'])
 console.log(mode,e.status.textContent)
}
