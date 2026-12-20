export function downloadName(date,ext,slot){
 const pad=n=>String(n).padStart(2,'0')
 const day=[date.getFullYear(),pad(date.getMonth()+1),pad(date.getDate())].join('-')
 return 'MS509-'+day+'-'+pad(date.getHours())+pad(date.getMinutes())+(slot?'-slot'+slot:'')+'.'+ext
}

export function rowsToAppend(prevCount,rows,cap=2000){
 return {append:rows.slice(prevCount,cap),truncated:rows.length>cap}
}

export function singleSlot(rows){
 const slot=rows[0]?.slot
 return slot&&rows.every(row=>row.slot===slot)?slot:undefined
}

// The last field or frame can change when a partial packet is completed.
export function unchangedRows(oldRows,newRows,limit){
 let i=0
 while(i<limit&&i<newRows.length){
  const before=oldRows[i],after=newRows[i]
  if(before.slot!==after.slot||Object.keys(before).some(key=>before[key]!==after[key]))break
  i++
 }
 return i
}
