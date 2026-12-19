// MS509 print routines EAB7 (levels), E623 (fields) and EDCB (end).
const clean=s=>s.replace(/[\x00-\x08\x0b-\x1f]/g,'').replaceAll('#',' ').trim()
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
   const body=clean(raw.slice(level?1:0))
   const lines=body.split(/\r\n?|\n/).map(clean).filter(Boolean)
   return {level,body,lines}
 }).filter(block=>block.lines.length)
}

export function parse(bytes){
 const wire=new TextDecoder('windows-1252').decode(bytes).replaceAll('‚','°')
 const rows=[], groups=[], text=[]
 let count=0
 for(const chunk of wire.split('\x07\x07')){
   const parts=blocks(chunk)
   if(!parts.length)continue
   count++
   let section='',group='',module='',frame=0
   const add=([name,value,unit='',min='',max='',status=''])=>{
     rows.push({report:count,module,section,group,name,value,unit,min,max,status})
   }
   text.push('Report '+count)
   for(const [i,{level,body,lines}] of parts.entries()){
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
 return {rows,groups,count,text:text.join('\n\n'),complete:wire.trimEnd().endsWith('\x07\x07')}
}

const columns=['Report','Module','Section','Group','Field','Value','Unit','Min','Max','Status']
export function csv(rows){
 const quote=v=>{
   const s=String(v)
   const guard=/^\s*[=+@-]/.test(s)&&!/^[-+]\d+(\.\d+)?$/.test(s)
   return '"'+(guard?"'":'')+s.replaceAll('"','""')+'"'
 }
 return [columns,...rows.map(row=>columns.map(c=>row[c==='Field'?'name':c.toLowerCase()]??''))]
   .map(row=>row.map(quote).join(',')).join('\r\n')+'\r\n'
}
