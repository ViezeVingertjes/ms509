if (window.top !== window.self) { document.body.textContent = 'Open this page directly.'; throw Error('framed') }
import {loadManifest,visibleImages,verify} from './manifest.mjs?rev=26'
import {transfer,portFilter,matches,verifyRestart} from './serial.mjs?rev=26'
import {platformOf,adviceFor,runningText,installResult,helperDeadline,stalled} from './ui-state.mjs?rev=26'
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
const platform=platformOf(navigator.userAgent)
const supported=native||platform!=='Android'&&navigator.serial
log('Flasher / '+platform+' / '+(native?'Linux helper':navigator.serial?'Web Serial':'No Web Serial'))
async function choose(){
 // Linux needs a fresh FTDI connection before the program handshake.
 adapter=null
 if(platform==='Linux'||platform==='ChromeOS'){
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
 el('intro').textContent='Keep the Linux helper terminal open until restart.'
 el('portStep').textContent='Let the helper select the scanner'
}
function identify(reply){
 const message=runningText(reply?.build,manifest)
 log(message)
 status(message)
 if(reply)return true
 el('phase').textContent='Check your scanner'
 el('status').classList.add('error')
 const chip=el('chip'),proceed=el('proceed')
 chip.checked=false
 proceed.disabled=true
 el('manual').hidden=false
 chip.focus()
 return new Promise(resolve=>{
  function finish(ok){
   clearTimeout(timeout)
   el('manual').hidden=true
   el('status').classList.remove('error')
   chip.onchange=proceed.onclick=el('cancel').onclick=null
   if(ok)status('Keep USB connected and this tab visible.')
   resolve(ok)
  }
  chip.onchange=()=>proceed.disabled=!chip.checked
  proceed.onclick=()=>{if(chip.checked)finish(true)}
  el('cancel').onclick=()=>finish(false)
  const timeout=setTimeout(()=>finish(false),120000)
 })
}
function promptScanner(){
 el('phase').textContent='Press ENTER on the scanner to start the update'
}

async function helperRequest(path,post,timeout=20000){
 try{
  const response=await fetch(path,{cache:'no-store',signal:AbortSignal.timeout(timeout),
   ...(post?{method:'POST',headers:{'X-MS509-Confirm':'M45PE16-PC-USB'}}:{})})
  if(response.status!==(post?202:200))throw Error('Helper unavailable or already used. Check the terminal.')
  if(!post)return await response.json()
 }catch(error){
  if(error.name==='TimeoutError'||error.name==='TypeError')throw Error(stalled)
  throw error
 }
}
async function desktopTransfer(id,update){
 await helperRequest(id,true)
 let previous={},deadline=performance.now()+20000,confirmed=false,identified=false
 for(;;){
  await new Promise(resolve=>setTimeout(resolve,300))
  const remaining=Math.ceil(deadline-performance.now())
  if(remaining<=0)throw Error(stalled)
  const state=await helperRequest('progress',false,Math.min(remaining,20000))
  if(state.programming&&!previous.programming)update(0,'Preparing scanner')
  if(state.count&&state.count!==previous.count){
   log('Helper confirmed '+state.count+' blocks')
   update(state.count)
  }
  if(state.phase==='done')return state
  if(state.phase==='failed')throw Object.assign(Error(state.message),{declined:state.declined,handshake:state.handshake})
  deadline=helperDeadline(previous,state,deadline,performance.now())
  previous=state
  if(state.needsConfirmation&&!confirmed){
   if(!await identify(null))throw Error('Confirmation cancelled or expired. Nothing was erased.')
   await helperRequest('confirm',true)
   confirmed=true
   deadline=performance.now()+20000
  }else if(!identified&&state.build!=null&&state.phase!=='verify'){
   identify(state)
   identified=true
  }
  if(state.phase==='prompt')promptScanner()
  if(state.phase==='verify')update(0,'Checking restart')
 }
}
function returnToSetup(){
 document.body.classList.remove('busy')
 back.hidden=el('meter').hidden=el('steps').hidden=true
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
function enable(){button.disabled=busy||!image||!check.checked||!supported}
async function prepare(){
 const id=select.value
 check.checked=false
 image=null
 el('retryCheck').hidden=el('digest').hidden=el('meter').hidden=true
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
  el('digest').open=false
  el('hash').textContent=entry.sha256
  const release=el('release')
  release.hidden=!entry.release
  if(entry.release)release.href='https://github.com/ViezeVingertjes/ms509/releases/tag/'+entry.release
  el('hash').title=entry.sha256
  const copy=el('copy')
  copy.textContent='Copy hash'
  copy.onclick=async()=>{
   try{
    await navigator.clipboard.writeText(entry.sha256)
    if(image===bytes)copy.textContent='Copied'
   }catch{
    if(image===bytes)copy.textContent='Select the hash below to copy it'
   }
  }
  el('digest').hidden=false
  status(supported?'':platform==='Android'?'Android is not supported. Use desktop Chrome or Edge.':
   'Web Serial unavailable. Open this site in desktop Chrome or Edge over HTTPS.')
  enable()
 }catch(e){if(select.value===id)status(e.message)}
}
document.addEventListener('visibilitychange',()=>{
 if(busy&&document.hidden&&document.body.classList.contains('busy')){
  el('visibility').hidden=false
  log(el('visibility').textContent)
 }
})
window.addEventListener('beforeunload',e=>{if(busy){e.preventDefault();e.returnValue=true}})
button.onclick=async()=>{
 if(busy||button.disabled||!check.checked)return
 busy=true
 el('retryCheck').hidden=true
 button.disabled=select.disabled=check.disabled=true
 let reported={},lock,selected=false,started,stopped=false,programming=false
 try{
  log('Install selected: '+images.get(select.value).file)
  const port=native?null:await choose()
  if(!native&&!port){
   status('Click Install again to choose the serial port.')
   return
  }
  log(native?'Using Linux helper':'Serial port selected')
  selected=true
  try{lock=await navigator.wakeLock?.request('screen')}catch{}
  document.body.classList.add('busy')
  el('visibility').hidden=true
  el('meter').hidden=false
  progress.removeAttribute('value')
  el('phase').textContent='Connecting to scanner'
  for(const field of ['fraction','estimate','count'])el(field).textContent=''
  status('Keep USB connected and this tab visible.')
  window.scrollTo(0,0)
  const update=(n,phase)=>{
   if(!n){
    if(phase==='Preparing scanner')programming=true
    if(phase)el('phase').textContent=phase
    return
   }
   programming=true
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
  const entry=images.get(select.value)
  if(native)reported=await desktopTransfer(entry.id,update)
  else{
   const active=await transfer(port,entry,image,update,undefined,undefined,adapter,log,
    {manifest,onIdentify:identify,onPrompt:promptScanner})
   if(entry.id!=='stock'){
    el('phase').textContent='Checking restart'
    reported=await verifyRestart(active,entry,log,manifest)
   }
  }
  const message=installResult(reported,manifest,entry)
  if(entry.checksum&&reported.verified!==true){
   el('verifyCommand').textContent='python3 flash_linux.py --verify-installed '+entry.version
   el('retryCheck').open=false
   el('retryCheck').hidden=false
  }
  log(message)
  el('phase').textContent='Transfer complete'
  status(message)
 }catch(e){
  failed(e)
  if(selected){
   stopped=true
   const advice=adviceFor({programming,native,declined:e.declined,handshake:e.handshake})
   el('phase').textContent=advice.title
   el('estimate').textContent=''
   if(!started)progress.value=0
   el('status').classList.toggle('error',!e.declined)
   status(e.message)
   const steps=el('steps')
   steps.replaceChildren()
   for(const step of advice.steps){
    const item=document.createElement('li')
    item.textContent=step
    steps.append(item)
   }
   steps.hidden=!advice.steps.length
   back.hidden=native
   back.textContent=programming?'Choose firmware for recovery':'Back to setup'
   if(native&&programming)steps.lastElementChild.append(' Restart the Linux helper to try again.')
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
 await prepare()
}catch{status('Firmware list unavailable. Reload the page.')}
