import {verify,transfer,files,portFilter,reconnect,testConnection,currentAdapter} from './serial.mjs?rev=8'
const el=id=>document.getElementById(id)
const select=el('image'),button=el('flash'),check=el('confirm'),progress=el('progress')
let image,busy=false,adapter=null
const reset=el('reset'),back=el('return')
const native=document.documentElement.dataset.native==='linux'&&location.hostname==='127.0.0.1'
el('adapter').hidden=native||!navigator.usb
const test=el('test'),events=el('events'),details=el('diagnostics')
const clock=performance.now()
function log(message){
 const seconds=((performance.now()-clock)/1000).toFixed(3)
 events.textContent+=seconds+'s  '+message+'\n'
 events.scrollTop=events.scrollHeight
}
function failed(error){
 const name=['NetworkError','NotFoundError','SecurityError','NotAllowedError','InvalidStateError','AbortError','TypeError'].includes(error.name)?error.name:'Error'
 log('Stopped: '+name+(error.handshake?' during handshake':''))
 details.open=true
}
el('download').onclick=()=>{
 const link=document.createElement('a')
 link.href=URL.createObjectURL(new Blob([events.textContent],{type:'text/plain'}))
 link.download='ms509-connection.txt'
 link.click()
 setTimeout(()=>URL.revokeObjectURL(link.href),1000)
}
const platform=/Windows/.test(navigator.userAgent)?'Windows':/Linux/.test(navigator.userAgent)?'Linux':/Macintosh/.test(navigator.userAgent)?'macOS':'Other'
log('Flasher 8 / '+platform+' / '+(native?'Linux helper':navigator.serial?'Web Serial':'No Web Serial'))
el('tools').hidden=native||!navigator.serial
const choose=()=>navigator.serial.requestPort({filters:[portFilter]})
test.onclick=async()=>{
 if(busy||native)return
 busy=check.disabled=select.disabled=reset.disabled=true
 check.checked=false
 enable()
 details.open=true
 log('Connection test only')
 try{
  const port=await choose()
  log('Serial port selected')
  status('Checking serial access. No update will start.')
  adapter=await currentAdapter(adapter,navigator.usb,log)
  const active=await reconnect(port,adapter,navigator.serial,log)
  await testConnection(active,log)
  log('Connection test passed')
  status('Port test passed. No update command sent.'+(adapter?' USB reset stays enabled for installation.':''))
 }catch(e){
  failed(e)
  status('Connection test stopped. '+e.message+' No update command sent.')
 }finally{
  if(adapter)log("USB reset remains enabled")
  busy=check.disabled=select.disabled=reset.disabled=false
  enable()
  details.scrollIntoView({block:'center'})
 }
}
if(native){
 el('intro').textContent='Linux desktop connection. Keep the helper terminal open during the update.'
 el('portStep').textContent='Close other serial apps and disconnect all other FTDI adapters. The Linux helper uses the single connected adapter.'
 el('warning').textContent='Starting the update can erase the scanner. Confirm the model before installing and keep USB connected until restart.'
}
async function desktopTransfer(id,update){
 const response=await fetch(id,{method:'POST',headers:{'X-MS509-Confirm':'M45PE16-PC-USB'}})
 if(response.status!==202)throw Error('Helper unavailable or already used. Check the terminal.')
 for(;;){
  await new Promise(resolve=>setTimeout(resolve,300))
  const state=await fetch('progress',{cache:'no-store'}).then(r=>r.json())
  if(state.count!==progress.value)log("Helper confirmed "+state.count+" blocks")
  update(state.count)
  if(state.phase==='done')return
  if(state.phase==='failed')throw Error(state.message)
 }
}
function returnToSetup(){
 document.body.classList.remove('busy')
 back.hidden=el('meter').hidden=true
 el('status').classList.remove('error')
 check.checked=false
 enable()
}
back.onclick=()=>{
 returnToSetup()
 status('Check that the scanner is still waiting for a PC before continuing.')
 el('adapter').scrollIntoView({block:'center'})
}
reset.onclick=async()=>{
 if(busy)return
 busy=reset.disabled=select.disabled=check.disabled=true
 check.checked=false
 adapter=null
 enable()
 try{
  const known=(await navigator.usb.getDevices()).filter(d=>d.vendorId===0x403&&d.productId===0x6001)
  log('Granted FTDI USB adapters: '+known.length)
  adapter=known.length===1&&!reset.dataset.chosen?known[0]:await navigator.usb.requestDevice({filters:[{vendorId:0x403,productId:0x6001}]})
  reset.dataset.chosen='yes'
  log('USB reset enabled for tests and installs')
  status('Adapter selected. Confirm PC mode and choose the same scanner in the serial port picker.')
 }catch(e){
  failed(e)
  status('No adapter selected. The standard connection is still available.')
 }finally{
  reset.textContent=adapter?'USB reset enabled. Change adapter':'Choose adapter for USB reset'
  busy=reset.disabled=select.disabled=check.disabled=false
  enable()
  el('status').scrollIntoView({block:'center'})
 }
}
const status=s=>el('status').textContent=s
function enable(){test.disabled=busy||!image||!navigator.serial;button.disabled=busy||!image||!check.checked||(!native&&!navigator.serial)}
async function prepare(){
 const id=select.value
 check.checked=false
 image=null
 el('meter').hidden=true
 enable()
 button.textContent=native?(id==='stock'?'Restore stock firmware':'Install Read My Car'):(id==='stock'?'Select port and restore stock':'Select port and install Read My Car')
 el('details').textContent=id==='stock'?'Restore the original M45PE16 application. External libraries and saved data are not restored.':'CAN-first detection, reorganized menus and updated live data. Existing language and code libraries stay in place.'
 status('Checking firmware...')
 try{
  const response=await fetch(files[id],{cache:'no-store'})
  const bytes=new Uint8Array(await response.arrayBuffer())
  await verify(bytes,id)
  if(select.value!==id)return
  image=bytes
  status(native||navigator.serial?'Image verified (61,056 bytes)':'Web Serial unavailable. Open this site in desktop Chrome or Edge over HTTPS.')
  enable()
 }catch(e){if(select.value===id)status(e.message)}
}
window.addEventListener('beforeunload',e=>{if(busy){e.preventDefault();e.returnValue=true}})
button.onclick=async()=>{
 if(busy||button.disabled||!check.checked)return
 busy=true
 reset.disabled=button.disabled=select.disabled=check.disabled=true
 let lock,selected=false,started,stopped=false
 try{
  log('Install selected: '+files[select.value])
  const port=native?null:await choose()
  log(native?'Using Linux helper':'Serial port selected')
  selected=true
  try{lock=await navigator.wakeLock?.request('screen')}catch{}
  document.body.classList.add('busy')
  el('meter').hidden=false
  progress.removeAttribute('value')
  el('phase').textContent='Connecting to scanner'
  for(const field of ['fraction','estimate','count'])el(field).textContent=''
  status('Keep USB connected and this tab open.')
  window.scrollTo(0,0)
  const update=(n,phase)=>{
   if(!n){
    if(phase)el('phase').textContent=phase
    return
   }
   started??=performance.now()
   progress.value=n
   el('phase').textContent=n===954?'Finishing transfer':'Writing firmware'
   el('fraction').textContent=Math.floor(100*n/954)+'%'
   el('count').textContent=n+' of 954 blocks confirmed'
   if(n>=25){
    const sec=Math.ceil((performance.now()-started)*(954-n)/(n-1)/1000)
    el('estimate').textContent=n===954?'':'About '+(sec>=60?Math.ceil(sec/60)+' min':Math.max(1,sec)+' sec')+' left'
   }
  }
  if(native)await desktopTransfer(select.value,update)
  else{
   adapter=await currentAdapter(adapter,navigator.usb,log)
   await transfer(port,select.value,image,update,undefined,undefined,adapter,log)
  }
  log('Transfer complete')
  el('phase').textContent='Transfer complete'
  status('All 954 blocks acknowledged. Wait for the scanner to restart and check its menu.')
 }catch(e){
  failed(e)
  if(selected){
   stopped=true
   el('phase').textContent=started?'Transfer stopped':'Connection stopped'
   el('estimate').textContent=''
   if(!started)progress.value=0
   el('status').classList.add('error')
   const advice=native?' Keep USB connected and check the helper terminal before taking further action.':e.handshake?
    ' Stop here. If the scanner still shows PC mode, see the desktop option below.':
    ' Check the recovery guide before retrying.'
   status(e.message+advice)
   back.hidden=native
  }else status('No port selected. No update started.')
 }
 finally{
  if(!stopped&&!(native&&selected))document.body.classList.remove('busy')
  if(adapter)log("USB reset remains enabled")
  reset.disabled=false
  el('status').scrollIntoView({block:'center'})
  busy=select.disabled=check.disabled=false;check.checked=false;enable();await lock?.release().catch(()=>{})}
}
check.onchange=enable
select.onchange=prepare
prepare()
