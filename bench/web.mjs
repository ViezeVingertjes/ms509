// Served only by the owner-run bench. The server has no USB command endpoint.
export function checkHome(reply,build){
 if(reply?.build!==build)throw Error('Expected v2.0.0 at Home.')
 return true
}

export async function checkDecline(kind,request,show,now=()=>performance.now()){
 let start
 const result=await request(()=>{
  start=now()
  show(kind==='esc'?'Press ESC on the scanner now.':'Do not press any key. Wait for the prompt to expire.')
 })
 if(start===undefined||result!=='declined')throw Error('Expected a prompt followed by a decline.')
 const elapsed=(now()-start)/1000
 if(kind==='timeout'?elapsed<28||elapsed>32:elapsed>=28)
  throw Error('Unexpected decline time of '+elapsed.toFixed(2)+' seconds.')
 return elapsed
}

export async function start(serial,source,devices=navigator,now=()=>performance.now()){
 if(window.top!==window.self)throw Error('Open the page directly.')
 const el=id=>document.getElementById(id)
 const button=el('next')
 const show=text=>el('phase').textContent=text
 const events=[]
 const log=line=>{
  const event=(performance.now()/1000).toFixed(3)+'s  '+line
  events.push(event)
  el('log').textContent+=event+'\n'
  el('log').scrollTop=el('log').scrollHeight
 }
 async function post(name,data){
  const response=await fetch(name,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
  if(!response.ok)throw Error('Bench session closed. Return to the terminal.')
 }
 if(!devices.usb||!devices.serial){
  show('Open this private URL in desktop Chrome or Edge on Linux.')
  button.disabled=true
  return
 }
 serial??=await import('./serial.mjs')
 const {loadManifest,verify}=source??await import('./manifest.mjs')
 const manifest=await loadManifest()
 const image=manifest.images.find(i=>i.id==='2.0.0')
 const bytes=new Uint8Array(await (await fetch(image.file)).arrayBuffer())
 await verify(bytes,image)
 let adapter,port,busy=false
 const evidence={}
 window.addEventListener('beforeunload',event=>{
  if(busy){event.preventDefault();event.returnValue=true}
 })
 document.addEventListener('visibilitychange',()=>{
  if(document.hidden&&busy)log('Keep this tab visible during the update.')
 })
 function action(label,fn){
  button.disabled=false
  button.textContent=label
  button.onclick=async()=>{
   button.disabled=true
   busy=true
   try{await fn()}
   catch(error){
    show('Test stopped. Check the scanner and return to the terminal.')
    el('info').textContent=error.message
    await post('failed',{events}).catch(()=>{})
   }finally{busy=false}
  }
 }
 const home=async()=>checkHome(await serial.identify(port,log,undefined,undefined,manifest),image.build)
 async function decisions(){
  const initial=await serial.verifyRestart(port,image,log,manifest)
  if(initial.verified!==true)throw Error('Initial checksum unavailable or different.')
  for(const kind of ['esc','timeout']){
   show('Checking Home before the '+kind+' test…')
   await home()
   evidence[kind]=await checkDecline(kind,
    prompt=>serial.enterPcMode(port,image,log,undefined,undefined,prompt),show,now)
   log(kind+' declined in '+evidence[kind].toFixed(2)+' seconds')
   show('Checking return to Home…')
   await new Promise(resolve=>setTimeout(resolve,1000))
   await home()
  }
  show('Both declines passed. Ready to reinstall v2.0.0.')
  el('info').textContent='Confirm U12 is M45PE16. Click below, then press ENTER on the scanner when asked.'
  action('Reinstall v2.0.0 on this M45PE16',install)
 }
 async function install(){
  await post('arm',{})
  show('Checking the scanner…')
  const active=await serial.transfer(port,image,bytes,(count,phase)=>{
   show(count?'Writing block '+count+' of 954':phase)
   if(count)evidence.blocks=count
  },undefined,undefined,adapter,log,{
   manifest,onIdentify:reply=>checkHome(reply,image.build),
   onPrompt:()=>{evidence.prompt=true;show('Press ENTER on the scanner now.')}
  })
  show('Checking the installed checksum…')
  const result=await serial.verifyRestart(active,image,log,manifest)
  if(result.verified!==true)throw Error('Installed checksum unavailable or different.')
  await post('done',{...evidence,build:result.build,sum:result.sum,events})
  show('Verified. Close this tab and return to the terminal.')
  el('info').textContent='Browser checks complete.'
  button.hidden=el('warning').hidden=true
 }
 action('Choose USB adapter',async()=>{
  adapter=await devices.usb.requestDevice({filters:[{vendorId:0x403,productId:0x6001}]})
  action('Choose serial port and start checks',async()=>{
   port=await devices.serial.requestPort({filters:[serial.portFilter]})
   await serial.currentAdapter(adapter,devices.usb,log)
   const ports=(await devices.serial.getPorts()).filter(serial.matches)
   if(ports.length!==1||ports[0]!==port)throw Error('Connect only the scanner.')
   await decisions()
  })
 })
}
if(typeof window!=='undefined')start().catch(()=>{
 document.getElementById('phase').textContent='Page setup failed. Return to the terminal.'
 document.getElementById('next').disabled=true
})
