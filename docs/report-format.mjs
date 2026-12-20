// MS509 print routines EAB7 (levels), E623 (fields) and EDCB (end).
const clean=s=>s.replace(/[\x00-\x08\x0b-\x1f\x81\x8d\x8f\x90\x9d]/g,'').replaceAll('#',' ').trim()
function field(line){
 const code=line.match(/^([PBCU][0-9A-F]{4})\s+(.+)$/)
 if(code)return [code[1],code[2]]
 const pair=line.match(/^(.+?)(?:\s*\t\s*| {2,})(.+)$/)
 if(!pair)return null
 const label=pair[1].replace(/\s*:$/,'').trim()
 const unit=label.match(/^(.+?)\(([^()]*)\)$/)
 return [unit?unit[1]:label,pair[2].trim(),unit?.[2]||'']
}
// A level-3 test carries two headings followed by measured value, lower
// limit, upper limit and status, in wire order. Keep unfamiliar layouts
// as separate fields instead of guessing positions from translated labels.
function testResult(lines){
 if(lines.length!==6||lines[0].includes('\t')||lines[1].includes('\t'))return null
 const fields=lines.slice(2).map(field)
 if(!fields.every(Boolean))return null
 const values=fields.map(f=>f[1])
 if(!values.slice(0,3).every(v=>/^[+-]?\d+(?:[.,]\d+)?$/.test(v)))return null
 const unit=lines[1].match(/\((.+)\)$/)?.[1]||lines[1]
 return [lines[0],values[0],unit,...values.slice(1)]
}

function blocks(chunk){
 return chunk.split('\x08\x08').map((raw,i)=>{
   const level=i&&/^[123]/.test(raw)?Number(raw[0]):0
   const content=raw.slice(level?1:0)
   // Batch fields carry the zero-based descriptor index, not the PID.
   const tagged=level===2?content.split(/\x1f([A-P])([A-P])/):[]
   const readings=[]
   for(let j=1;j<tagged.length;j+=3){
     const descriptor=(tagged[j].charCodeAt(0)-65)*16+tagged[j+1].charCodeAt(0)-65
     const value=clean(tagged[j+2]).split(/[\r\n]/)[0]
     if(value)readings.push({descriptor,value})
   }
   const body=readings.length?readings.map(r=>r.value).join('\n'):clean(content)
   const lines=body.split(/\r\n?|\n/).map(clean).filter(line=>line&&!/^-{18}$/.test(line))
   return {level,body,lines,readings}
 }).filter(block=>block.lines.length)
}

export function findSlotStart(bytes,from){
 for(let i=from;i<=from+16&&i+2<bytes.length;i++){
   if(bytes[i]===7&&bytes[i+1]===7)break
   if(bytes[i]===29&&bytes[i+1]===82&&bytes[i+2]>=49&&bytes[i+2]<=51)return i
 }
 return -1
}

export function parse(bytes){
 const wire=new TextDecoder('windows-1252').decode(bytes).replaceAll('‚','°')
 const rows=[], groups=[], text=[]
 let count=0,lastSlot=0,from=0
 for(const raw of wire.split('\x07\x07')){
   // Windows-1252 is single-byte. Keep offsets aligned with the raw download.
   const start=findSlotStart(bytes,from)
   const slot=start<0?0:bytes[start+2]-48
   const chunk=slot?raw.slice(start-from):raw
   from+=raw.length+2
   const parts=blocks(slot?chunk.slice(3):chunk)
   if(!parts.length)continue
   lastSlot=slot
   count++
   let section='',group='',module='',frame=0
   const add=([name,value,unit='',min='',max='',status=''],descriptor='')=>{
     rows.push({...(slot?{slot,descriptor,frame:frame||""}:{}),report:count,module,section,group,name,value,unit,min,max,status})
   }
   text.push(slot?'Slot '+slot:'Report '+count)
   for(const [i,{level,body,lines,readings}] of parts.entries()){
     text.push(body)
     const next=parts[i+1]?.level
     if(level===1){
       section=lines.shift()
       group=''
       frame=0
       const address=lines[0]?.match(/^(\$[0-9a-f]{2,8})\s*\t/i)
       if(address)module=address[1]
       if(!lines.length&&next!==2&&next!==3)add(['Message',section])
     }else if(level===2){
       group=''
       if(slot&&readings.length){
         group='Frame '+(++frame)
         groups.push('Slot '+slot+' · '+group+'\n'+body)
         for(const {descriptor,value} of readings){
           const pair=field(value)||field(value.replace(/^(.+\S) (\S+)$/,'$1  $2'))
           add(pair||['Reading',value],descriptor)
         }
         continue
       }
       // Named parents precede nested tests. Consecutive data-only
       // blocks form a sequence, while a single key/value can be metadata.
       if(next===3||(!field(lines[0])&&lines.length>1)){
         group=lines.shift()
       }else if(lines.every(field)&&(frame||next===2&&field(parts[i+1].lines[0]))){
         group='Frame '+(++frame)
         groups.push(body)
       }
     }else if(level===3){
       const result=testResult(lines)
       if(result){add(result);continue}
     }
     for(const line of lines)add(field(line)||['Message',line])
   }
 }
 return {rows,groups,count,text:text.join('\n\n'),complete:(!lastSlot||lastSlot===3)&&wire.trimEnd().endsWith('\x07\x07')}
}

const standard=['Report','Module','Section','Group','Field','Value','Unit','Min','Max','Status']
export function csv(rows){
 const columns=rows.some(row=>row.slot)?[...standard,'Slot','Frame','Descriptor']:standard
 return [columns,...rows.map(row=>columns.map(c=>row[c==='Field'?'name':c.toLowerCase()]??''))]
   .map(row=>row.map(csvCell).join(',')).join('\r\n')+'\r\n'
}

export function csvCell(value){
 const s=String(value)
 const guard=/^\s*[=+@-]/.test(s)&&!/^[-+]\d+([.,]\d+)?$/.test(s)
 return '"'+(guard?"'":'')+s.replaceAll('"','""')+'"'
}
