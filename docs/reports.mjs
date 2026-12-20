if (window.top !== window.self) { document.body.textContent = 'Open this page directly.'; throw Error('framed') }
import {parse,csv} from './report-format.mjs?rev=23'
import {downloadName,rowsToAppend,singleSlot,unchangedRows} from './report-view.mjs?rev=23'
const el=id=>document.getElementById(id)
const buffer=new Uint8Array(1048576)
let reader, bytes=buffer.subarray(0,0), data=parse(bytes), index=0, pending
function append(parent,tag,text){
 const node=document.createElement(tag)
 if(text!==undefined)node.textContent=text
 parent.append(node)
 return node
}
const visible=[]
let note,partial
function tables(previous,data){
 const root=el('report')
 const keep=unchangedRows(previous.rows,data.rows,visible.length)
 // Remove only the changed suffix and any headings it leaves empty.
 while(visible.length>keep){
   const {tr,block,heading}=visible.pop()
   tr.remove()
   if(visible.at(-1)?.block!==block)block.remove()
   if(visible.at(-1)?.heading!==heading)heading.remove()
 }
 note?.remove()
 partial?.remove()
 const {append:added,truncated}=rowsToAppend(keep,data.rows)
 for(const row of added){
   const test=!!row.status
   const last=visible.at(-1)
   let {heading,block,table}=last||{}
   if(last?.row.report!==row.report){
     heading=append(root,'h2','MS509 · '+(row.slot?'Slot '+row.slot:'Report '+row.report))
   }
   if(heading!==last?.heading||row.section!==last.row.section||test!==!!last.row.status){
     const section=row.section
     block=append(root,'article')
     append(block,'h3',test?section+' · Results':section||'Scanner data')
     const wrap=append(block,'div')
     table=append(wrap,'table')
     if(test){
       const head=append(append(table,'thead'),'tr')
       for(const name of ['Monitor','Test','Value','Unit','Min','Max','Status'])append(head,'th',name)
     }
     table=append(table,'tbody')
   }
   const tr=append(table,'tr')
   visible.push({tr,block,heading,table,row})
   if(test){
     for(const key of ['group','name','value','unit','min','max','status'])append(tr,'td',row[key])
   }else{
     append(tr,'th',[row.group,row.name].filter(Boolean).join(' · '))
     append(tr,'td',[row.value,row.unit].filter(Boolean).join(' '))
   }
 }
 const last=visible.at(-1)
 if(!data.complete&&last?.row.report===data.count)partial=append(last.heading,'span',' (partial)')
 if(truncated)note=append(root,'p','Showing the first 2,000 rows. Downloads include all rows.')
 else if(!data.rows.length)note=append(root,'pre',data.text)
}
function render(){
 clearTimeout(pending)
 pending=false

 const previous=data
 data=parse(bytes)
 index=Math.min(index,Math.max(0,data.groups.length-1))
 if(reader)status.textContent=bytes.length&&!data.complete?'Receiving data…':'Connected'
 el('results').hidden=!bytes.length
 el('hint').hidden=!reader||!!bytes.length
 el('open').hidden=!!bytes.length||!!reader
 document.body.classList.toggle('loaded',!!bytes.length)
 el('count').textContent=bytes.length?(data.complete?'Report received':'Partial report')+' · '+bytes.length+' bytes':'NO REPORT'
 tables(previous,data)
 for(const id of ['save','csv','print'])el(id).disabled=!data.text
 el('csv').disabled=!data.rows.length
 el('raw').disabled=el('clear').disabled=!bytes.length
 frameControls()
}
function frameControls(){
 el('panel').hidden=!data.groups.length
 el('position').textContent='Frame '+(index+1)+' of '+data.groups.length
 el('frame').textContent=data.groups[index]||''
 el('prev').disabled=index===0
 el('next').disabled=index+1>=data.groups.length
}
el('prev').onclick=()=>{index--;frameControls()}
el('next').onclick=()=>{index++;frameControls()}
el('clear').onclick=()=>{bytes=new Uint8Array();index=0;render()}
el('print').onclick=()=>window.print()
el('open').onclick=()=>el('file').click()
el('file').onchange=async()=>{
 const file=el('file').files[0]
 if(!file)return
 el('file').value=''
 if(file.size>buffer.length||!file.size)return alert('Choose a nonempty MS509 capture up to 1 MiB.')
 const input=new Uint8Array(await file.arrayBuffer())
 if(reader||bytes.length)return
 if(!input.some((v,i)=>v===8&&input[i+1]===8&&[49,50,51].includes(input[i+2])))
   return alert('No MS509 report markers found.')
 buffer.set(input)
 bytes=buffer.subarray(0,input.length)
 render()
}
function download(ext,content,type){
 const link=document.createElement('a')
 link.href=URL.createObjectURL(new Blob([content],{type}))
 link.download=downloadName(new Date(),ext,singleSlot(data.rows))
 link.click()
 setTimeout(()=>URL.revokeObjectURL(link.href),30000)
}
el('save').onclick=()=>download('txt',data.text,'text/plain')
el('raw').onclick=()=>download('bin',bytes,'application/octet-stream')
el('csv').onclick=()=>download('csv','\ufeff'+csv(data.rows),'text/csv;charset=utf-8')
const button=el('connect'), status=el('status')
button.onclick=async()=>{
 button.disabled=true
 if(reader){
   await reader.cancel().catch(()=>{})
   return
 }
 let port
 try{
   el('open').disabled=true
   const selected=await navigator.serial.requestPort({filters:[{usbVendorId:0x403,usbProductId:0x6001}]})
   await selected.open({baudRate:57600})
   port=selected
   reader=port.readable.getReader()
   document.body.classList.add('connected')
   render()
   button.textContent='Disconnect'
   button.disabled=false
   status.textContent='Connected'
   while(true){
     const {value,done}=await reader.read()
     if(done)break
     if(bytes.length+value.length>buffer.length)throw Error('1 MiB limit reached. Save and clear the capture.')
     buffer.set(value,bytes.length)
     bytes=buffer.subarray(0,bytes.length+value.length)
     // Batch incoming bytes before updating the preview.
     clearTimeout(pending)
     pending=setTimeout(render,250)
     if(value.length)status.textContent='Receiving data…'
   }
   status.textContent='Disconnected'
 }catch(error){
   status.textContent=error.name==='NotFoundError'?'No port selected':error.message
 }finally{
   button.disabled=true
   reader?.releaseLock()
   reader=null
   if(port)await port.close().catch(()=>{status.textContent='Port closed unexpectedly'})
   document.body.classList.remove('connected')
   el('open').disabled=false
   button.textContent='Connect'
   button.disabled=false
   render()
 }
}
if(!navigator.serial){
 button.disabled=true
 status.textContent='Web Serial unavailable. Use desktop Chrome or Edge over HTTPS.'
}
