// Feed the actual Reports page its own file-input format without saving a VIN.
import './reports.mjs'
const el=id=>document.getElementById(id)
const status=document.createElement('p')
document.querySelector('main').prepend(status)
el('connect').hidden=true
el('clear').hidden=true
document.querySelector('header').hidden=true
async function finish(review){
 const response=await fetch(review==='fail'?'failed':'preview',{
  method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({review})
 })
 if(response.ok)status.textContent='Review recorded. Close this tab and return to the terminal.'
}
try{
 const bytes=await (await fetch('capture.bin')).arrayBuffer()
 const transfer=new DataTransfer()
 transfer.items.add(new File([bytes],'slots.bin'))
 el('file').files=transfer.files
 await el('file').onchange()
 if(el('results').hidden)throw Error('Missing report')
 status.textContent='Check the slots, values and units below. Use Save CSV to check the file. '
 // The Reports page hides ordinary main paragraphs once a file is loaded.
 el('results').prepend(status)
 for(const [label,review] of [['Preview and CSV correct','pass'],['Cannot check yet','skip'],['Report incorrect','fail']]){
  const button=document.createElement('button')
  button.textContent=label
  button.onclick=()=>finish(review)
  status.append(button)
 }
}catch{await finish('fail')}
