import {verify} from './manifest.mjs?rev=24'
export function frame(bytes,i){
 const addr=i*64, body=bytes.slice(addr,addr+64)
 if(!Number.isInteger(i)||i<0||body.length!==64)throw Error('Invalid block')
 const data=new Uint8Array([85,170,addr>>8,addr&255,...body,0])
 data[68]=data.reduce((a,b)=>a+b,0)&255
 return data
}
const wait=ms=>new Promise(r=>setTimeout(r,ms))
const starts=(a,b)=>b.every((v,i)=>a[i]===v)
export async function resetAdapter(device){
 if(device.vendorId!==0x403||device.productId!==0x6001)throw Error('Wrong USB adapter')
 await device.open()
 try{await device.reset()}
 finally{await device.close().catch(()=>{})}
}

export async function transfer(port,image,bytes,update,sleep=wait,now=()=>performance.now(),adapter=null,log=()=>{},hooks={}){
 await verify(bytes,image)
 log('Image SHA-256 verified, '+bytes.length+' bytes')
 if(adapter){
  const serial=globalThis.navigator.serial
  const granted=(await serial.getPorts()).filter(matches)
  if(granted.length!==1||granted[0]!==port)throw Error('Cannot confirm scanner port')
  adapter=await currentAdapter(adapter,navigator.usb,log)
  let retryBuild
  for(let trial=0;trial<2;trial++){
   const identity=await session(port,bytes,update,sleep,now,log,'entry',undefined,{...hooks,retryBuild})
   retryBuild=identity?.build
   adapter=await currentAdapter(adapter,navigator.usb,log)
   let resetAt
   port=await reconnect(port,adapter,serial,log,sleep,()=>{resetAt=now()},identity?port:null)
   adapter=await currentAdapter(adapter,navigator.usb,log)
   const result=await session(port,bytes,update,sleep,now,log,'program',resetAt)
   if(result!=='stale')return port
   if(!identity)throw Error('Cannot confirm the scanner for a second reset. No firmware blocks sent.')
   log('Reset window expired before handshake')
  }
  throw Error('Connection delayed twice. Keep the tab visible and retry. No firmware blocks sent.')
 }
 await session(port,bytes,update,sleep,now,log,'both',undefined,hooks)
 return port
}

async function session(port,bytes,update,sleep,now,log,mode,resetAt,hooks={}){
 await openPort(port,log)
 let reader,writer
 try{
  reader=port.readable.getReader()
  writer=port.writable.getWriter()
 }catch(e){
  reader?.releaseLock()
  await port.close().catch(()=>{})
  throw e
 }
 let discarded=0
 function drain(){
   discarded+=buf.length
   buf.length=0
 }
 let received=0,sent=0,confirmed=0
 let buf=[],failure,wake,closing=false
 const pump=(async()=>{
   try{while(!closing){
     const {value,done}=await reader.read()
     if(done)break
     if(!received)log('First serial input, '+value.length+' bytes')
     received+=value.length
     buf.push(...value)
     if(buf.length>512)throw Error('Unexpected serial data')
     wake?.()
   }}catch(e){failure=e}
   if(!closing)failure??=Error('USB disconnected')
   wake?.()
 })()
 // One consumer at a time. Wake it directly from the read pump, including
 // when the device disconnects. The injected sleep advances a virtual clock.
 function receive(n,ms){
   return new Promise((resolve,reject)=>{
     let timer,finished=false
     function finish(expired=false){
       if(finished||(!expired&&!failure&&buf.length<n))return
       finished=true
       wake=null
       clearTimeout(timer)
       if(failure)reject(failure)
       else resolve(buf.splice(0,n))
     }
     wake=finish
     finish()
     if(finished)return
     if(sleep===wait)timer=setTimeout(()=>finish(true),ms)
     else sleep(ms).then(()=>finish(true),reject)
   })
 }
 let timedOut=false
 async function send(data){
   if(failure)throw failure
   let timer
   try{
     await Promise.race([
       writer.write(Uint8Array.from(data)),
       new Promise((_,reject)=>{
         timer=setTimeout(()=>{
           timedOut=true
           reject(Error('USB write timed out. Nothing further was sent.'))
           // Abort may itself be waiting on the in-flight write.
           Promise.resolve(writer.abort()).catch(()=>{})
         },2000)
       })
     ])
     sent+=data.length
   }finally{clearTimeout(timer)}
 }
 try{
   await configure(port,log)
   update(0,'Waiting for the scanner')
   // Stop on any reply, including a partial one. Require a full signature.
   if(buf.length)throw Error('Port already sending data. Check the selected device')
   if(mode!=='program'){
     await sleep(600)
     if(buf.length)throw Error('Unexpected data before request')
     async function command(last){
       for(const b of [0,82,77,67,45,80,67,last]){
         if(failure)throw failure
         if(buf.length)throw Error("Unexpected data before request completed. Nothing was sent beyond this request.")
         await send([b])
         if(b!==last)await sleep(80)
       }
     }
     async function identifyHome(){
       await command(63)
       // Keep listening through the reply window to reject duplicate bytes.
       const reply=await receive(2,440)
       const build=reply[0]
       const manifest=hooks.manifest
       const known=!manifest||manifest.images.some(i=>i.build===build)||manifest.legacyBuilds?.[build]
       if(reply.length===1&&build>=0x91&&(known||build>=0xa0))return {build}
       if(reply.length){
         if(mode!=='identify')throw Error('Unexpected identification reply. Nothing was erased.')
         log('Ignoring unexpected identification reply')
       }
       return null
     }
     async function requestEntry(requirePrompt){
       update(0,'Requesting PC mode')
       await command(10)
       let prompted=false,end=now()+35000
       while(now()<end){
         const [byte]=await receive(1,end-now())
         if(byte===undefined||now()>end)break
         if(byte===0x7b&&(!requirePrompt||prompted)){
           log('Automatic PC mode confirmed')
           await sleep(750)
           if(buf.length)throw Error('Unexpected input before update. No update started.')
           return 'entered'
         }
         if(byte===0x7c)return 'declined'
         if(byte===0x7a&&!prompted){
           prompted=true
           end=now()+35000
           hooks.onPrompt?.()
         }else log('Ignoring unexpected PC mode reply')
       }
       throw Error('No answer from the scanner. Nothing was erased.')
     }
     if(mode==='checksum'){
       await command(35)
       const reply=await receive(5,2500)
       if(!reply.length)return null
       if(reply.length!==4||reply[0]!==reply[3])throw Error('Invalid checksum reply.')
       return {build:reply[0],sum:reply[1]*256+reply[2]}
     }
     if(mode==='request')return await requestEntry(hooks.requirePrompt)
     const identity=await identifyHome()
     if(mode==='identify')return identity
     if(hooks.retryBuild!==undefined&&identity?.build!==hooks.retryBuild)
       throw Error('Cannot confirm the same scanner for a second reset. No firmware blocks sent.')
     const accepted=await hooks.onIdentify?.(identity)
     if(!identity&&accepted!==true)throw Error('Confirm the U12 chip before continuing.')
     if(buf.length)throw Error('Unexpected input before update. No update started.')
     const running=hooks.manifest?.images.find(i=>i.build===identity?.build)
     if(identity&&await requestEntry(running?.confirm)==='declined'){
       const error=Error('Declined on the scanner. Nothing was erased.')
       error.declined=true
       throw error
     }
     if(mode==='entry')return identity
   }
   if(mode==='program'){
    const gap=now()-resetAt
    log('Reset to handshake '+Math.round(gap)+' ms')
    if(gap>1000)return 'stale'
   }
   const preamble=sent
   for(let attempt=0;attempt<5&&!buf.length;attempt++){
     log("Handshake attempt "+(attempt+1))
     for(let i=0;i<10&&!buf.length;i++){
       if(failure)throw failure
       await send([85,170,65,117,116,101,108])
       // Web Serial can queue several writes before the FTDI transmits one.
       // Give the receive pump a turn and limit the outstanding requests.
       await sleep(60)
     }
     await sleep(100)
     if(!buf.length)await sleep(450)
   }
   const reply=await receive(10,450)
   log("Handshake requests "+((sent-preamble)/7)+", reply length "+reply.length)
   // The desktop updater reads up to ten bytes but only requires
   // the six-byte signature. Never accept a reply on length alone.
   const signature=starts(reply,[85,170,68,111,119,110])?'Down':
                   starts(reply,[83,84,68,111,119,110])?'STDown':null
   if(!signature){
     log(reply.length<6?'Incomplete download signature':'Unrecognized download signature')
     const reason=reply.length?'Unexpected PC mode reply ('+reply.length+' bytes)':'No reply from scanner'
     const err=Error(reason+'. No firmware blocks sent.')
     err.handshake=true
     throw err
   }
   log('Download signature confirmed ('+signature+', '+reply.length+' bytes)')
   update(0,'Preparing scanner')
   await sleep(500)
   buf=[]
   for(let i=0;i<954;i++){
     const block=frame(bytes,i)
     if(i===0)update(0,'Waiting for first block confirmation')
     let ok=false,unexpected=false
     for(let attempt=0;attempt<5;attempt++){
       if(failure)throw failure
       drain()
       await send(block)
       await sleep(40)
       const ack=await receive(5,500)
       if(starts(ack,[85,170,68,79,78])){
         // The MS509 can append a byte to DON. Keep it out of the next reply.
         // Replies have no block ID. After retransmission give any duplicate
         // a full response interval to arrive before sending the next frame.
         if(attempt)await sleep(550)
         else if(!buf.length)await sleep(20)
         if(failure)throw failure
         if(i===0)log('First confirmation trailing bytes '+buf.length)
         drain()
         ok=true
         break
       }
       log('Block '+(i+1)+' attempt '+(attempt+1)+' reply length '+ack.length)
       if(ack.length)unexpected=true
       await sleep(150)
       drain()
     }
     if(!ok)throw Error((unexpected?'Unexpected reply':'No reply')+' at block '+(i+1)+' after 5 attempts.')
     confirmed=i+1
     if(confirmed===1||confirmed%100===0||confirmed===954)log('Confirmed '+confirmed+' blocks')
     update(i+1,'Writing block '+(i+1)+' of 954')
   }
   for(let i=0;i<3;i++){await send([85,170,69,78,68]);await sleep(200)}
   log('Sent all three completion messages')
 }finally{
   log('Discarded buffered bytes '+discarded)
   log('Bytes written '+sent+', received '+received+', confirmed blocks '+confirmed)
   closing=true
   await reader.cancel().catch(()=>{})
   await pump
   reader.releaseLock()
   writer.releaseLock()
   const closed=port.close().then(()=>log('Port closed'),()=>log('Port close failed'))
   if(!timedOut)await closed
 }
}

export const portFilter={usbVendorId:0x403,usbProductId:0x6001}
const options={baudRate:57600,dataBits:8,stopBits:1,parity:'none',flowControl:'none'}
const lines={dataTerminalReady:true,requestToSend:true,break:false}
export function checkPort(port){
 const info=port.getInfo()
 if(info.usbVendorId!==portFilter.usbVendorId||info.usbProductId!==portFilter.usbProductId)
   throw Error('Wrong USB adapter')
 if(port.connected===false)throw Error('Selected port disconnected. Select the current port again.')
}
export async function openPort(port,log){
 checkPort(port)
 log('Opening FTDI serial port at 57600 8N1')
 await port.open(options)
 log('Serial port open')
}
export async function configure(port,log){
 if(port.setSignals){
  await port.setSignals(lines)
  log('DTR and RTS on, break off')
 }
}
export async function testConnection(port,log,delay=wait){
 // No writer, handshake, firmware, or WebUSB reset.
 await openPort(port,log)
 try{
  await configure(port,log)
  if(port.getSignals){
   try{
    const s=await port.getSignals()
    log('CTS '+Number(s.clearToSend)+' DSR '+Number(s.dataSetReady)+' DCD '+Number(s.dataCarrierDetect)+' RI '+Number(s.ringIndicator))
   }catch{log('Modem signals unavailable')}
  }
  await delay(700)
  checkPort(port)
  if(!port.readable||!port.writable)throw Error('Serial streams unavailable')
  log('Serial streams available. No bytes sent')
 }finally{
  await port.close()
  log('Serial port closed')
 }
}

export function matches(port){
 const info=port.getInfo()
 return info.usbVendorId===portFilter.usbVendorId && info.usbProductId===portFilter.usbProductId
}

// A USB reset can replace the SerialPort object after reset() resolves.
// Never assign a previously granted second port to a transfer.
export async function reconnect(port,adapter,serial,log,delay=wait,onReset=()=>{},provenPort=null){
 checkPort(port)
 if(!adapter){
  log('Direct serial connection without USB reset')
  return port
 }
 const granted=async()=> (await serial.getPorts()).filter(matches)
 const before=await granted()
 if(before.length!==1||before[0]!==port)
   throw Error('Cannot identify a single FTDI port. Disconnect other adapters and select the scanner again.')
 let removed=false,added=new Set()
 const disconnect=e=>{
  if(e.target===port){removed=true;log('Original port disconnected')}
 }
 const connect=e=>{
  if(matches(e.target)){added.add(e.target);log('FTDI port connected')}
 }
 serial.addEventListener('disconnect',disconnect)
 serial.addEventListener('connect',connect)
 try{
  log('USB reset requested')
  await resetAdapter(adapter)
  onReset()
  log('USB reset complete. Waiting for serial driver')
  // Reopen as soon as the replacement is visible. Retain the grace
  // period for drivers which keep the existing port across reset.
  for(let n=0;n<35&&!added.size;n++)await delay(10)
  for(let n=0;n<40;n++){
   const current=await granted()
   if(current.length>1||added.size>1){
    log('Ambiguous FTDI ports after reset')
    throw Error('Multiple FTDI ports appeared. No port selected.')
   }
   const next=current[0]
   if(next&&next.connected!==false){
    if(next===port&&((!removed&&!added.size)||(removed&&added.has(next)))){
     if(next!==provenPort)throw Error('Could not confirm the scanner port after USB reset. Select the scanner again.')
     log('Reconnect: original port')
     return next
    }
    if(removed&&added.has(next)){
     log('Reconnect: replacement port')
     return next
    }
   }
   await delay(100)
  }
  log('Port reconnect timeout')
  throw Error('Could not confirm the scanner port after USB reset. Select the scanner again.')
 }finally{
  serial.removeEventListener('disconnect',disconnect)
  serial.removeEventListener('connect',connect)
 }
}

// A USBDevice can also be replaced. Match locally, never log the serial.
export async function currentAdapter(selected,usb,log){
 if(!selected)return null
 const devices=(await usb.getDevices()).filter(d=>d.vendorId===0x403&&d.productId===0x6001)
 const same=devices.filter(d=>d===selected||Boolean(selected.serialNumber&&d.serialNumber===selected.serialNumber))
 if(devices.length!==1||same.length!==1){
  log('Selected USB adapter absent or ambiguous')
  throw Error('Cannot confirm the selected adapter. Choose the scanner USB adapter again.')
 }
 log('Selected USB adapter confirmed')
 return same[0]
}

export function identify(port,log,sleep=wait,now=()=>performance.now(),manifest){
 return session(port,null,()=>{},sleep,now,log,'identify',undefined,{manifest})
}

export function enterPcMode(port,image,log,sleep=wait,now=()=>performance.now(),onPrompt){
 return session(port,null,()=>{},sleep,now,log,'request',undefined,{onPrompt,requirePrompt:image.confirm})
}

async function samePort(port){
 const ports=(await navigator.serial.getPorts()).filter(matches)
 return ports.length===1&&ports[0]===port
}

export async function checksumAfterRestart(port,log,sleep=wait,now=()=>performance.now()){
 for(const pause of [3500,1200]){
  await sleep(pause)
  if(!await samePort(port))throw Error('Cannot confirm scanner port after restart.')
  const reply=await session(port,null,()=>{},sleep,now,log,'checksum')
  if(reply)return reply
  if(pause===3500)log('Scanner still silent. Retrying checksum.')
 }
 return null
}

function versionFor(manifest,build){
 return manifest.images.find(i=>i.build===build)?.version??manifest.legacyBuilds?.[build]
}

// Never issue an update handshake while checking a restart.
async function buildAfterRestart(port,log,manifest,sleep,now,requireVersion=false){
 for(const pause of [3500,1200,1200]){
  await sleep(pause)
  if(!await samePort(port))return null
  const result=await identify(port,log,sleep,now,manifest)
  if(result&&(!requireVersion||versionFor(manifest,result.build)))return result.build
  log('No recognized version on this check')
 }
 return null
}

export async function versionAfterRestart(port,log,manifest,sleep=wait,now=()=>performance.now()){
 const build=await buildAfterRestart(port,log,manifest,sleep,now,true)
 return build===null?undefined:versionFor(manifest,build)
}

export async function verifyRestart(port,image,log,manifest,sleep=wait,now=()=>performance.now()){
 if(image.checksum){
  const result=await checksumAfterRestart(port,log,sleep,now)
  if(result)return {...result,version:versionFor(manifest,result.build),
   verified:result.build===image.build&&result.sum===image.sum}
  log('No checksum reply. Checking the build instead.')
 }
 const build=await buildAfterRestart(port,log,manifest,sleep,now)
 return {build,sum:null,verified:build!==null&&build!==image.build?false:null,version:build===null?undefined:versionFor(manifest,build)}
}
