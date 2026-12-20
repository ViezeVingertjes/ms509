import assert from 'node:assert/strict'
import {checkDecline,checkHome} from '../bench/web.mjs'
let clock=0
const now=()=>clock, note=()=>{}
for(const [kind,result,delay,valid] of [
 ['esc','declined',1,true],['timeout','declined',30,true],
 ['timeout','declined',16,false],['esc','declined',30,false],
 ['esc','entered',2,false],['timeout','entered',30,false]
]){
 const run=()=>checkDecline(kind,async prompt=>{prompt();clock+=delay*1000;return result},note,now)
 if(valid)assert.equal(await run(),delay)
 else await assert.rejects(run)
}
await assert.rejects(checkDecline('esc',async()=> 'declined',note,now))
assert.throws(()=>checkHome(null,160))
assert.throws(()=>checkHome({build:159},160))
assert.equal(checkHome({build:160},160),true)
console.log('Browser bench requires the expected build, prompt, decline and timing')

// Exercise the browser controller with fake devices, including the final
// explicit user click. This test never requests a real port.
const image={id:'2.0.0',build:160,sum:4660,file:'candidate.bin'}
const elements=Object.fromEntries(['phase','info','log','warning','next'].map(id=>[id,{}]))
globalThis.window={addEventListener(){}}
globalThis.document={getElementById:id=>elements[id],addEventListener(){}}
const adapter={},port={}
const fakeNavigator={
 usb:{requestDevice:async()=>adapter},
 serial:{requestPort:async()=>port,getPorts:async()=>[port]}
}
const response=[],requests=[]
const fakeSerial={
 matches:p=>p===port,
 currentAdapter:async()=>adapter,
 verifyRestart:async()=>({verified:true,build:image.build,sum:image.sum}),
 identify:async()=>({build:160}),
 enterPcMode:async(p,i,l,s,n,prompt)=>{
  prompt()
  clock+=requests.length?30000:900
  requests.push('decision')
  return 'declined'
 },
 transfer:async(p,i,b,progress,s,n,d,log,hooks)=>{
  assert.equal(p,port)
  assert.equal(d,adapter)
  assert.equal(response[0][0],'arm')
  hooks.onIdentify({build:160})
  hooks.onPrompt()
  progress(954)
  return p
 }
}
globalThis.fetch=async(path,options)=>{
 if(options)response.push([path,JSON.parse(options.body)])
 return {ok:true,arrayBuffer:async()=>new ArrayBuffer(4)}
}
const {start}=await import('../bench/web.mjs')
await start(fakeSerial,{loadManifest:async()=>({images:[image]}),verify:async()=>{}},fakeNavigator,now)
await elements.next.onclick()
await elements.next.onclick()
assert.equal(requests.length,2,elements.info.textContent)
assert.equal(response.length,0)
assert.match(elements.next.textContent,/Reinstall/)
await elements.next.onclick()
assert.equal(response[1][0],'done')
assert.equal(response[1][1].timeout,30)
assert.equal(response[1][1].blocks,954)
assert.equal(response[1][1].prompt,true)
console.log('Browser handoff and explicit install approval passed')
