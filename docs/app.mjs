import {loadManifest,visibleImages,verify} from './manifest.mjs?rev=23'
import {transfer,portFilter,matches,currentAdapter,versionAfterRestart} from './serial.mjs?rev=23'
const el=id=>document.getElementById(id)
const select=el('image'),button=el('flash'),check=el('confirm'),progress=el('progress')
let manifest,images,image,busy=false,adapter=null
const back=el('return')
const native=document.documentElement.dataset.native==='linux'&&location.hostname==='127.0.0.1'

const events=el('events'),details=el('diagnostics')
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
log('Flasher 15 / '+platform+' / '+(native?'Linux helper':navigator.serial?'Web Serial':'No Web Serial'))
async function choose(){
 // Linux needs a fresh FTDI connection before the program handshake.
 adapter=null
 if(platform==='Linux'){
  if(!navigator.usb)throw Error('USB reset unavailable. Use the Linux desktop installer.')
  const devices=(await navigator.usb.getDevices()).filter(d=>d.vendorId===1027&&d.productId===24577)
  if(devices.length>1)throw Error('Disconnect other FTDI adapters before installing.')
  adapter=devices[0]||await navigator.usb.requestDevice({filters:[{vendorId:1027,productId:24577}]})
 }
 const ports=(await navigator.serial.getPorts()).filter(matches)
 if(ports.length>1)throw Error('Multiple FTDI ports found. Disconnect other adapters and restart Chrome.')
 if(adapter&&ports.length===1)return ports[0]
 if(adapter&&navigator.userActivation&&!navigator.userActivation.isActive)return null
 return navigator.serial.requestPort({filters:[portFilter]})
}
if(native){
 el('mode').textContent='Disconnect from the vehicle. Hold LEFT while plugging in USB to enter PC mode.'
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
 status('Check the scanner screen before continuing.')
 button.scrollIntoView({block:'center'})
}
const status=s=>el('status').textContent=s
function enable(){button.disabled=busy||!image||!check.checked||(!native&&!navigator.serial)}
async function prepare(){
 const id=select.value
 check.checked=false
 image=null
 el('meter').hidden=true
 enable()
 button.textContent=id==='stock'?'Restore original firmware':'Install '+select.selectedOptions[0].textContent
 const entry=images.get(id)
 el('details').textContent=entry.details
 status('Checking firmware...')
 try{
  const response=await fetch(entry.file,{cache:'no-store'})
  const bytes=new Uint8Array(await response.arrayBuffer())
  await verify(bytes,entry)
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
 button.disabled=select.disabled=check.disabled=true
 let reported,lock,selected=false,started,stopped=false,programming=false
 try{
  log('Install selected: '+images.get(select.value).file)
  const port=native?null:await choose()
  if(!native&&!port){
   status('USB adapter selected. Click the same button again to choose the serial port.')
   return
  }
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
    if(phase==='Preparing scanner')programming=true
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
   const active=await transfer(port,images.get(select.value),image,update,undefined,undefined,adapter,log)
   if(select.value!=='stock'){
    el('phase').textContent='Checking restart'
    try{reported=await versionAfterRestart(active,log,manifest)}
    catch{log('Restart check unavailable')}
    log(reported?'Scanner reported v'+reported:'No version reply. Check the screen.')
   }
  }
  log('Transfer complete')
  el('phase').textContent='Transfer complete'
  if(reported){
   const same=images.get(select.value).version===reported
   el('phase').textContent=same?'Restart confirmed':'Check installed version'
   status(same?'Read My Car v'+reported+' is running. You can disconnect USB.':'Scanner reported v'+reported+'. Check the screen before continuing.')
  }else status('All 954 blocks acknowledged. Wait for the scanner to restart and check its menu.')
 }catch(e){
  failed(e)
  if(selected){
   stopped=true
   el('phase').textContent=(started||programming)?'Transfer stopped':'Connection stopped'
   el('estimate').textContent=''
   if(!started)progress.value=0
   el('status').classList.add('error')
   const advice=programming?' Keep USB connected. Save the log and check the recovery guide.':native?' Keep USB connected and check the helper terminal before taking further action.':e.handshake?
    ' Stop here. If the scanner still shows PC mode, see the desktop option below.':
    ' Check the recovery guide before retrying.'
   status(e.message+advice)
   back.hidden=native
  }else status((e.name==='NotFoundError'?'No scanner selected.':e.message)+' No update started.')
 }
 finally{
  if(!stopped&&!(native&&selected))document.body.classList.remove('busy')
  el('status').scrollIntoView({block:'center'})
  busy=select.disabled=check.disabled=false;if(selected)check.checked=false;enable();await lock?.release().catch(()=>{})}
}
check.onchange=enable
select.onchange=prepare
enable()
try{
 manifest=await loadManifest()
 images=new Map(visibleImages(manifest,location.hostname,native).map(entry=>[entry.id,entry]))
 for(const entry of images.values())select.add(new Option(entry.label,entry.id,entry.default,entry.default))
 el('release').href='https://github.com/ViezeVingertjes/ms509/releases/tag/v'+images.get(select.value).version
 await prepare()
}catch{status('Firmware list unavailable. Reload the page.')}
