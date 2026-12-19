export const files={
 '1.7.1':'Read-My-Car-MS509-M45PE16-v1.7.1.bin',
 '1.8.0':'Read-My-Car-MS509-M45PE16-v1.8.0.bin',
 rmc:'Read-My-Car-MS509-M45PE16-v1.9.0.bin',
 '1.7.0':'Read-My-Car-MS509-M45PE16-v1.7.0.bin',stock:'Autel-MS509-M45PE16-Stock.bin'}
export const hashes={
 '1.7.1':'ba3d94d9fe34d32d57bc885d6931191c0bc996205756dddd3004091560f9c049',
 '1.8.0':'b712c57f125fbcc07008d820d588d03386e862eef241844ed86069c55c5e5ab0',
 rmc:'2514fae1316ec5ccd2d6737a84b70010e347ca6b995effd96215412aa1b5e2e9',
 '1.7.0':'6b4892e211421971874bd4cc65d663a81bb111f2bc94e70e7545212641c9a6ea',
 stock:'d5500e5f38edada53e519207fd0f48ca65faf002bd9e912ddaac57fb322cf5df'
}
export async function verify(bytes,id){
 const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('')
 if(bytes.length!==61056||digest!==hashes[id]) throw Error('Image verification failed. Reload the page.')
}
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

export async function transfer(port,id,bytes,update,sleep=wait,now=()=>performance.now(),adapter=null,log=()=>{}){
 await verify(bytes,id)
 log('Image SHA-256 verified, '+bytes.length+' bytes')
 if(adapter){
  const serial=globalThis.navigator.serial
  const granted=(await serial.getPorts()).filter(matches)
  if(granted.length!==1||granted[0]!==port)throw Error('Cannot confirm scanner port')
  for(let trial=0;trial<2;trial++){
   await session(port,bytes,update,sleep,now,log,'entry')
   let resetAt
   port=await reconnect(port,adapter,serial,log,sleep,()=>{resetAt=now()})
   const result=await session(port,bytes,update,sleep,now,log,'program',resetAt)
   if(result!=='stale')return port
   log('Reset window expired before handshake')
  }
  throw Error('Connection delayed twice. Keep the tab visible and retry. No firmware blocks sent.')
 }
 await session(port,bytes,update,sleep,now,log,'both')
 return port
}

async function session(port,bytes,update,sleep,now,log,mode,resetAt){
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
 let buf=[],failure,closing=false
 const pump=(async()=>{
   try{while(!closing){
     const {value,done}=await reader.read()
     if(done)break
     if(!received)log('First serial input, '+value.length+' bytes')
     received+=value.length
     buf.push(...value)
     if(buf.length>512)throw Error('Unexpected serial data')
   }}catch(e){failure=e}
   if(!closing)failure??=Error('USB disconnected')
 })()
 async function receive(n,ms){
   const end=now()+ms
   while(buf.length<n && now()<end){
     if(failure)throw failure
     await sleep(5)
   }
   return buf.splice(0,n)
 }
 const send=async data=>{await writer.write(Uint8Array.from(data));sent+=data.length}
 try{
   await configure(port,log)
   update(0,'Waiting for the scanner')
   // Stop on any reply, including a partial one. Require a full signature.
   if(buf.length)throw Error('Port already sending data. Check the selected device')
   if(mode!=='program'){
     await sleep(600)
     if(buf.length)throw Error('Unexpected data before request')
     if(mode==='version'){
       for(const b of [0,82,77,67,45,80,67,63]){
         if(failure)throw failure
         await send([b])
         await sleep(80)
       }
       const reply=await receive(1,650)
       if(!buf.length)return ({145:'1.1.1',146:'1.2.0',147:'1.3.0',148:'1.3.1',149:'1.4.0',150:'1.4.1',151:'1.5.0',152:'1.5.1',153:'1.6.0',154:'1.6.1',155:'1.6.2',156:'1.7.0',157:'1.7.1',158:'1.8.0',159:'1.9.0'})[reply[0]]
       return
     }
     update(0,'Requesting PC mode')
     // The home screen polls the UART between keypad scans.
     for(const b of [0,82,77,67,45,80,67,10]){
       if(failure)throw failure
       await send([b])
       await sleep(80)
     }
     const entry=await receive(1,350)
     if(entry.length){
       if(entry[0]!==0x7b||buf.length)throw Error('Unexpected PC mode confirmation. No update started.')
       log('Automatic PC mode confirmed')
       await sleep(750)
     }else log('No automatic confirmation. Checking manual PC mode')
     if(buf.length)throw Error('Unexpected input before update. No update started.')
     if(mode==='entry')return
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
   await port.close().then(()=>log('Port closed'),()=>log('Port close failed'))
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
export async function reconnect(port,adapter,serial,log,delay=wait,onReset=()=>{}){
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
    if(next===port&&!removed&&!added.size){
     log('Original port still present')
     return next
    }
    if(removed&&added.has(next)){
     log('Replacement port confirmed')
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
 if(same.length!==1){
  log('Selected USB adapter absent or ambiguous')
  throw Error('Cannot confirm the selected adapter. Choose the scanner USB adapter again.')
 }
 log('Selected USB adapter confirmed')
 return same[0]
}

// Never issue an update handshake while checking a restart.
export async function versionAfterRestart(port,log,sleep=wait,now=()=>performance.now()){
 for(const pause of [3500,1200,1200]){
  await sleep(pause)
  const ports=(await navigator.serial.getPorts()).filter(matches)
  if(ports.length!==1||ports[0]!==port)return
  const result=await session(port,null,()=>{},sleep,now,log,'version')
  if(result)return result
  log('No recognized version on this check')
 }
}
