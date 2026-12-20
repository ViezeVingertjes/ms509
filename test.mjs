import {execFileSync} from 'node:child_process'
import './test_ui.mjs'
import {readFile} from 'node:fs/promises'
import assert from 'node:assert/strict'
import {identify,enterPcMode,verifyRestart,transfer,resetAdapter,reconnect,testConnection,currentAdapter,versionAfterRestart} from './docs/serial.mjs'
import {loadManifest,visibleImages,verify} from './docs/manifest.mjs'
const manifest=await loadManifest(async path=>({ok:true,json:async()=>JSON.parse(await readFile(new URL('./docs/'+path,import.meta.url)))}))
const candidate={status:'test'}
const staged={images:[...manifest.images,candidate]}
for(const [host,native,visible] of [['viezevingertjes.github.io',false,false],['localhost',false,true],['127.0.0.1',false,true],['example.com',true,true]]){
 assert.equal(visibleImages(staged,host,native).includes(candidate),visible)
}
const current=manifest.images.find(i=>i.default)
for(const image of manifest.images)for(const signature of [[85,170,68,111,119,110],[83,84,68,111,119,110]])for(const extra of [0,4]){
 let ms=0
 const bytes=new Uint8Array(await readFile(new URL('./docs/'+image.file,import.meta.url)))
 let controller,n=0,end=0,retries=0,bad=false
 const port={
  getInfo:()=>({usbVendorId:1027,usbProductId:24577}),
  async open(){},async close(){},
  readable:new ReadableStream({start(c){controller=c}}),
  writable:new WritableStream({write(a){
   if(a.length===1){if(!extra&&a[0]===63)controller.enqueue(Uint8Array.of(159));if(!extra&&a[0]===10)controller.enqueue(Uint8Array.of(123));return}
   if(a.length===7){controller.enqueue(Uint8Array.from(signature.slice(0,3)));controller.enqueue(Uint8Array.from([...signature.slice(3),...Array(extra).fill(0)]));return}
   if(a.length===5){assert.equal(n,954);assert.deepEqual([...a],[85,170,69,78,68]);end++;return}
   assert.equal(a.length,69)
   assert.equal(a[2]*256+a[3],64*n)
   assert.deepEqual(a.slice(4,68),bytes.slice(n*64,n*64+64))
   assert.equal(a[68],a.slice(0,68).reduce((x,y)=>x+y,0)%256)
   if(!n&&extra===0&&retries++<3)return
   if(n===1&&!bad){bad=true;controller.enqueue(new Uint8Array(5));return}
   n++
   const ack=[85,170,68,79,78]
   if(extra)controller.enqueue(Uint8Array.from(ack))
   else if(signature[0]===83){
    controller.enqueue(Uint8Array.from(ack))
    controller.enqueue(Uint8Array.of(0))
   }else controller.enqueue(Uint8Array.of(...ack,0))
  }})
 }
 const events=[]
 await transfer(port,image,bytes,()=>{},async delay=>{ms+=delay},()=>ms,null,s=>events.push(s),{manifest,onIdentify:()=>true})
 assert.ok(events.some(s=>s.startsWith('Download signature confirmed ('+(signature[0]===83?'STDown':'Down'))))
 assert.equal(events.filter(s=>s.startsWith('Block 1 attempt')).length,extra?0:3)
 assert.ok(events.includes('Confirmed 954 blocks'))
 assert.equal(events.includes('Automatic PC mode confirmed'),!extra)
 assert.equal(end,3)
 assert.ok(events.includes('Discarded buffered bytes '+(extra?0:954)))
 assert.ok(events.includes('Block 2 attempt 1 reply length 5'))
 bytes[0]^=1
 await assert.rejects(verify(bytes,image))
 console.log(image.id,signature[0]===83?'STDown':'Down',signature.length+extra,'bytes passed')
}

const bytes=new Uint8Array(await readFile(new URL('./docs/'+current.file,import.meta.url)))
// A host token spans eight single-byte writes. "any" adds another chunk
// relative to the preceding write. Successful transfers default to DON.
const cases=JSON.parse(await readFile(new URL('./test/protocol-cases.json',import.meta.url)))
function fixture(scenario){
 let ms=0,input,index=0,token='',closed=false
 const events=[],writes=[],pending=[]
 function deliver(){
  while(pending.length&&pending[0].at<=ms)input.enqueue(pending.shift().bytes)
 }
 const sleep=async delay=>{ms+=delay;deliver()}
 const port={
  getInfo:()=>({usbVendorId:1027,usbProductId:24577}),
  async close(){closed=true},
  async open(){
   closed=false
   this.readable=new ReadableStream({start(c){input=c}})
   this.writable=new WritableStream({write(a){
    let host=Buffer.from(a).toString('hex')
    if(a.length===1){
     token+=host
     if(token.length<16)return
     host=token
     token=''
     if(!scenario.phase)return
    }
    writes.push(host)
    if(a.length===69)host='frame'
    if(index===scenario.steps.length){
     if(scenario.expect==='ok'&&host==='frame')input.enqueue(Uint8Array.of(85,170,68,79,78))
     return
    }
    assert.equal(host,scenario.steps[index].host,scenario.name)
    do{
     const step=scenario.steps[index++]
     if(step.device)pending.push({at:ms+step.delay_ms,bytes:Buffer.from(step.device,'hex')})
    }while(scenario.steps[index]?.host==='any')
    deliver()
   }})
  }
 }
 return {port,sleep,now:()=>ms,log:line=>events.push(line),events,writes,check(){
  assert.equal(index,scenario.steps.length,scenario.name)
  assert.equal(token,'')
  assert.ok(closed&&!port.readable.locked&&!port.writable.locked)
  for(const line of scenario.log)assert.ok(events.some(s=>s.includes(line)),scenario.name)
 }}
}
for(const scenario of cases){
 const image=manifest.images.find(i=>i.id===scenario.image)
 const data=new Uint8Array(await readFile(new URL('./docs/'+image.file,import.meta.url)))
 const {port,sleep,now,log,events,writes,check}=fixture(scenario)
 Object.defineProperty(globalThis,'navigator',{configurable:true,value:{serial:{getPorts:async()=>[port]}}})
 if(scenario.phase==='identify'){
  assert.deepEqual(await identify(port,log,sleep,now,manifest),scenario.build===null?null:{build:scenario.build})
  assert.equal(writes.length,1)
  check()
  continue
 }
 if(scenario.phase==='entry'){
  let prompts=0
  const result=enterPcMode(port,image,log,sleep,now,()=>prompts++)
  if(scenario.expect==='error:No answer'){
   await assert.rejects(result,/No answer from the scanner. Nothing was erased/)
   assert.ok(now()>=35000&&now()<37000)
  }else assert.equal(await result,scenario.expect==='ok'?'entered':'declined')
  assert.equal(prompts,scenario.prompts)
  assert.equal(writes.length,1)
  check()
  continue
 }
 if(scenario.phase==='verify'){
  const target={...image,version:'2.0.0',build:160,sum:4660,checksum:true}
  const result=await verifyRestart(port,target,log,{...manifest,images:[target]},sleep,now)
  assert.equal(result.verified,scenario.verified)
  assert.equal(result.build,scenario.build)
  assert.equal(writes.length,scenario.steps.length)
  check()
  continue
 }
 let confirmed=0
 const result=transfer(port,image,data,n=>{confirmed=n},sleep,now,null,log,{manifest,onIdentify:()=>true})
 if(scenario.expect==='ok'){
  await result
  assert.equal(confirmed,954)
  assert.deepEqual(writes.slice(-3),Array(3).fill('55aa454e44'))
 }else{
  await assert.rejects(result,new RegExp(scenario.expect.slice(6)))
  assert.equal(confirmed,0)
  assert.ok(events.some(s=>s.endsWith('confirmed blocks 0')))
  assert.ok(writes.length>0&&writes.length<=50)
 }
 assert.equal(writes.filter(s=>s.length===138).length,
  confirmed?confirmed+(scenario.retries??0):scenario.steps.filter(s=>s.host==='frame').length)
 check()
}
console.log('Shared protocol cases passed')
for(const [response,error] of [['7b',/No answer/],['7a7c',/Declined on the scanner/],['7a',/No answer/],['00a07a7a',/No answer/],['',/No answer/],[null,/Confirm/],['7a7b',/No reply from scanner/]]){
 const steps=[{host:'00524d432d50433f',device:response===null?'':'a0',delay_ms:0}]
 if(response!==null)steps.push({host:'00524d432d50430a',device:response,delay_ms:0})
 const {port,sleep,now,log,writes,check}=fixture({phase:'flow',steps,log:[]})
 let prompts=0
 const result=transfer(port,current,bytes,()=>{},sleep,now,null,log,{manifest,onPrompt:()=>prompts++})
 await assert.rejects(result,e=>{
  assert.match(e.message,error)
  assert.equal(Boolean(e.declined),response==='7a7c')
  return true
 })
 assert.equal(prompts,Number(Boolean(response?.includes('7a'))))
 assert.equal(writes.some(h=>h==='55aa417574656c'),response==='7a7b')
 check()
}
for(const reply of ['9e','a0','a1','a2']){
 const {port,sleep,now,log,check}=fixture({phase:'verify',steps:[
  {host:'00524d432d504323',device:'',delay_ms:0},
  {host:'00524d432d504323',device:'',delay_ms:0},
  {host:'00524d432d50433f',device:reply,delay_ms:0}
 ],log:[]})
 navigator.serial.getPorts=async()=>[port]
 const result=await verifyRestart(port,{...current,checksum:true},log,manifest,sleep,now)
 assert.equal(result.verified,parseInt(reply,16)===current.build?null:false)
 assert.equal(result.build,parseInt(reply,16))
 check()
}
for(const reply of ['a01234','a01234a1','a01234a000']){
 const {port,sleep,now,log,writes,check}=fixture({phase:'verify',steps:[
  {host:'00524d432d504323',device:reply,delay_ms:0}
 ],log:[]})
 navigator.serial.getPorts=async()=>[port]
 await assert.rejects(verifyRestart(port,{...current,checksum:true},log,manifest,sleep,now),/Invalid checksum/)
 assert.equal(writes.length,1)
 check()
}
// A duplicate prompt must not extend the wait. Late ENTER cannot start programming.
{
 const {port,sleep,now,log,check}=fixture({phase:'entry',steps:[
  {host:'00524d432d50430a',device:'7a',delay_ms:0},
  {host:'any',device:'7a',delay_ms:34900},
  {host:'any',device:'7b',delay_ms:35100}
 ],log:[]})
 let prompts=0
 await assert.rejects(enterPcMode(port,current,log,sleep,now,()=>prompts++),/No answer/)
 assert.equal(prompts,1)
 assert.equal(now(),36160)
 check()
}
// A suspended browser may run the read callback before an overdue timer.
{
 const {port,sleep,now,log,check}=fixture({phase:'entry',steps:[
  {host:'00524d432d50430a',device:'7a',delay_ms:0},
  {host:'any',device:'7b',delay_ms:35100}
 ],log:[]})
 await assert.rejects(enterPcMode(port,current,log,t=>sleep(t>30000?t+200:t),now),/No answer/)
 check()
}
for(const fail of [true,false]){
 const trace=[]
 const usb={requestDevice:async()=>({vendorId:1027,productId:24577,
  async open(){trace.push('open')},async reset(){trace.push('reset');if(fail)throw Error('denied')},
  async close(){trace.push('close')}})}
 if(fail)await assert.rejects(resetAdapter(await usb.requestDevice()),/denied/)
 else await resetAdapter(await usb.requestDevice())
 assert.deepEqual(trace,['open','reset','close'])
}
console.log('Connection failures and USB reset passed')

for(const mode of ['unproven','recycled','same','replace','ambiguous','unknown','denied']){
 const listeners={}
 let current=[],oldOpened=false,writes=0,opens=0
 const port=()=>({
  getInfo:()=>({usbVendorId:1027,usbProductId:24577}),
  async open(){opens++;if(this===old)oldOpened=true},
  async close(){},async setSignals(){},
  readable:{},writable:{getWriter(){writes++}}
 })
 const old=port(),fresh=port()
 current=[old]
 const serial={getPorts:async()=>current,
  addEventListener:(type,fn)=>listeners[type]=fn,
  removeEventListener:type=>delete listeners[type]}
 const adapter={vendorId:1027,productId:24577,async open(){},async close(){},
  async reset(){if(mode==='denied')throw Error('denied')}}
 const delay=async()=>{
  if(mode==='unproven'||mode==='same'||current[0]!==old)return
  listeners.disconnect({target:old})
  current=mode==='ambiguous'?[fresh,port()]:[mode==='recycled'?old:fresh]
  if(mode!=='unknown')listeners.connect({target:current[0]})
 }
 const trace=[]
 const result=reconnect(old,adapter,serial,s=>trace.push(s),delay,()=>{},mode==='same'?old:null)
 if(mode==='replace'){
  await testConnection(await result,()=>{},async()=>{})
  assert.equal(oldOpened,false)
  assert.ok(trace.includes('Reconnect: replacement port'))
  assert.equal(opens,1)
 }else{
  await assert.rejects(result,['same','recycled','unproven'].includes(mode)?/Could not confirm the scanner port after USB reset/:undefined)
  assert.equal(opens,0)
 }
 assert.equal(writes,0)
 assert.deepEqual(listeners,{})
}
console.log('Port replacement, ambiguity, timeout and no-write tests passed')

const device={vendorId:1027,productId:24577,serialNumber:'fixture'}
const replacement={...device}
const diagnostic=[]
for(const list of [[replacement],[],[{...device,serialNumber:'other'}],[device,replacement],[device,{...device,serialNumber:'other'}]]){
 const check=currentAdapter(device,{getDevices:async()=>list},line=>diagnostic.push(line))
 if(list[0]===replacement)assert.equal(await check,replacement)
 else await assert.rejects(check,/Cannot confirm/)
}
assert.ok(!diagnostic.join('').includes('fixture'))
console.log('USB identity and log privacy passed')

function replacingSerial(initial){
 let current=initial
 const handlers={}
 return {
  getPorts:async()=>[current],
  addEventListener:(name,fn)=>handlers[name]=fn,
  removeEventListener:name=>delete handlers[name],
  replace(){
   handlers.disconnect({target:current})
   current={...initial}
   handlers.connect({target:current})
  }
 }
}
for(const mode of ['stale','swapped','silent','other']){
 let ms=0,opens=0,resets=0,tokens=0,requests=0
 const port={
  getInfo:()=>({usbVendorId:1027,usbProductId:24577}),
  async open(){
   opens++
   if(opens===2)ms+=5000
   let input
   this.readable=new ReadableStream({start(c){input=c}})
   this.writable=new WritableStream({write(a){
    if(a.length!==1){requests++;throw Error('Unexpected handshake')}
    if(a[0]===63){
     if(opens===1)input.enqueue(Uint8Array.of(159))
     else if(mode==='other')input.enqueue(Uint8Array.of(158))
    }
    if(a[0]===10){tokens++;input.enqueue(Uint8Array.of(123))}
   }})
  },
  async close(){}
 }
 const adapter={...device,async open(){},async close(){},async reset(){resets++;navigator.serial.replace()}}
 navigator.serial=replacingSerial(port)
 navigator.usb={getDevices:async()=>mode==='stale'||(resets&&mode==='swapped')?[]:[adapter]}
 await assert.rejects(transfer(port,current,bytes,()=>{},async t=>{ms+=t},()=>ms,adapter,()=>{},
  {manifest,onIdentify:()=>true}),/Cannot confirm/)
 assert.equal(requests,0)
 assert.equal(tokens,mode==='stale'?0:1)
 assert.equal(resets,tokens)
 if(mode==='swapped')assert.equal(opens,1)
}
for(const delays of [[5000,0],[4000,5000],[0]]){
 let ms=0,lookups=0,resets=0,opened=0,blocks=0,finish=0,requests=0
 const log=[]
 const port={
  getInfo:()=>({usbVendorId:1027,usbProductId:24577}),
  async open(){
   opened++
   const entry=opened%2===1
   const gap=entry?0:delays[resets-1]
   ms+=gap
   let input
   this.readable=new ReadableStream({start(c){input=c}})
   const cmd=[]
   this.writable=new WritableStream({write(a){
    if(entry){
     assert.equal(a.length,1)
     cmd.push(a[0])
     if(cmd.length===8){
      if(cmd[7]===63){input.enqueue(Uint8Array.of(159));cmd.length=0;return}
      assert.deepEqual(cmd,[0,82,77,67,45,80,67,10])
      input.enqueue(Uint8Array.of(123))
     }
     return
    }
    assert.equal(gap,0,'stale connection wrote data')
    if(a.length===7){requests++;input.enqueue(Uint8Array.of(85,170,68,111,119,110))}
    else if(a.length===69){
     assert.equal(a[2]*256+a[3],64*blocks++)
     input.enqueue(Uint8Array.of(85,170,68,79,78,0))
    }else{assert.equal(a.length,5);assert.equal(blocks,954);finish++}
   }})
  },
  async close(){}
 }
 const serial=replacingSerial(port)
 Object.defineProperty(globalThis,'navigator',{configurable:true,value:{serial}})
 const adapter={...device,async open(){},async close(){},async reset(){resets++;navigator.serial.replace()}}
 navigator.usb={getDevices:async()=>{lookups++;return [adapter]}}
 const result=transfer(port,current,bytes,()=>{},async t=>{ms+=t},()=>ms,adapter,s=>log.push(s),{manifest})
 const timeout=delays.at(-1)>0
 if(timeout)await assert.rejects(result,/delayed twice/)
 else await result
 assert.equal(resets,delays.length)
 assert.equal(lookups,1+2*resets)
 assert.equal(requests,timeout?0:1)
 assert.equal(finish,timeout?0:3)
 assert.equal(blocks,timeout?0:954)
 assert.equal(log.filter(s=>s.includes('expired')).length,delays.filter(Boolean).length)
}
console.log('Automatic PC mode, delayed reset recovery and repeated timeout passed')

// A late duplicate from a retransmitted frame must not confirm block two.
{
 let clock=0,controller,first=0,second=0,duplicate=false
 const ack=()=>controller.enqueue(Uint8Array.of(85,170,68,79,78,0))
 const port={
  getInfo:()=>({usbVendorId:1027,usbProductId:24577}),
  async open(){},async close(){},
  readable:new ReadableStream({start(c){controller=c}}),
  writable:new WritableStream({write(a){
   if(a.length===1)return
   if(a.length===7)return controller.enqueue(Uint8Array.of(85,170,68,111,119,110))
   assert.equal(a.length,69)
   if(!a[3]&&++first===2){ack();duplicate=true}
   if(a[3]){assert.equal(a[3],64);second++}
  }})
 }
 await assert.rejects(transfer(port,current,bytes,()=>{},async ms=>{
  clock+=ms
  if(duplicate&&ms>=500){ack();duplicate=false}
 },()=>clock,null,()=>{},{manifest,onIdentify:()=>true}),/No reply at block 2/)
 assert.equal(first,2)
 assert.equal(second,5)
 assert.equal(duplicate,false)
}

for(const [response,expected] of [[145,'1.1.1'],[146,'1.2.0'],[147,'1.3.0'],[148,'1.3.1'],[149,'1.4.0'],[150,'1.4.1'],[151,'1.5.0'],[152,'1.5.1'],[153,'1.6.0'],[154,'1.6.1'],[155,'1.6.2'],[156,'1.7.0'],[157,'1.7.1'],[158,'1.8.0'],[159,'1.9.0'],[160,'2.0.0'],[161,'2.0.1'],[0,undefined],[null,undefined],['slow','1.3.0']]){
 let ms=0,input
 const written=[]
 const port={
  getInfo:()=>({usbVendorId:1027,usbProductId:24577}),
  async open(){this.readable=new ReadableStream({start(c){input=c}})},async close(){},
  writable:new WritableStream({write(a){
   written.push(...a)
   if(response==='slow'){if(written.length===16)input.enqueue(Uint8Array.of(147))}
   else if(written.length%8===0&&response!==null)input.enqueue(Uint8Array.of(response))
  }})
 }
 navigator.serial.getPorts=async()=>[port]
 assert.equal(await versionAfterRestart(port,()=>{},manifest,async t=>{ms+=t},()=>ms),expected)
 assert.deepEqual(written,Array(response==='slow'?2:expected?1:3).fill([0,82,77,67,45,80,67,63]).flat())
}
console.log('Duplicate reply isolation and read-only version check passed')

{
 let aborted=false,closed=false,writes=0
 const port={
  getInfo:()=>({usbVendorId:1027,usbProductId:24577}),
  async open(){},async close(){closed=true},
  readable:new ReadableStream(),
  writable:{getWriter:()=>({
   write(){writes++;return new Promise(()=>{})},
   abort(){aborted=true;return new Promise(()=>{})},
   releaseLock(){}
  })}
 }
 const started=performance.now()
 await assert.rejects(identify(port,()=>{},async()=>{}),/USB write timed out. Nothing further was sent./)
 assert.ok(performance.now()-started>=1990)
 assert.ok(aborted&&closed&&!port.readable.locked)
 assert.equal(writes,1)
}
{
 let input,requested
 const port={
  getInfo:()=>({usbVendorId:1027,usbProductId:24577}),
  async open(){},async close(){},
  readable:new ReadableStream({start(c){input=c}}),
  writable:new WritableStream({write(a){if(a[0]===10)requested()}})
 }
 const ready=new Promise(r=>{requested=r})
 const delays=[]
 const result=enterPcMode(port,current,()=>{},async delay=>{
  delays.push(delay)
  if(delay>34000)return new Promise(()=>{})
 })
 await ready
 await new Promise(resolve=>setImmediate(resolve))
 input.enqueue(Uint8Array.of(122,123))
 await new Promise(resolve=>setImmediate(resolve))
 assert.equal(delays.at(-1),750)
 assert.ok(!delays.includes(5))
 assert.equal(await result,'entered')
}
console.log('Write timeout and event-driven replies passed')

const readText=path=>readFile(new URL(path,import.meta.url),'utf8')
const page=await readText('./docs/index.html')
assert.ok(page.includes('<select id="image" aria-label="Firmware"></select>'))
const app=await readText('./docs/app.mjs')
assert.ok(app.includes('serial.mjs?rev='+manifest.rev))
assert.ok((await readText('./README.md')).includes('/releases/tag/v'+current.version))
const reference=await readText('./FIRMWARE.md')
for(const image of manifest.images){
 assert.ok(reference.includes(image.file))
 assert.ok(reference.includes(image.sha256))
}
console.log('Installer versions, release links and published hashes agree')

execFileSync(process.execPath,['test/flasher-page.mjs'],{stdio:'inherit'})
