import {execFileSync} from 'node:child_process'
import {downloadName,rowsToAppend,singleSlot,unchangedRows} from './docs/report-view.mjs'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {parse,csv,csvCell,findSlotStart} from './docs/report-format.mjs'
const input=Buffer.from('\r\n\b\b1Live#Data\r\n\b\b2RPM \t810\r\n\b\b2RPM \t920\r\n\x07\x07')
for(let n=0;n<input.length;n++)assert.equal(parse(input.subarray(0,n)).complete,false)
const report=parse(input)
assert.equal(report.complete,true)
assert.deepEqual(report.groups,['RPM \t810','RPM \t920'])
assert.equal(report.rows[1].group,'Frame 2')
const sample=parse(Buffer.from('\b\b1Control Module\r\n$0001 \tCAN\x07\x07\r\n\b\b1Freeze Frame\r\nTEMP(\x82C)    15\r\n\b\b1Tests\r\n\b\b2Sensor B\r\n\b\b3$12 Test\r\nVoltage(V)\r\nMEAS: \t2.01\r\nMIN : \t0\r\nMAX : \t1\r\nSTS : \tFail\x07\x07','latin1'))
assert.equal(sample.count,2)
assert.equal(sample.groups.length,0)
assert.equal(sample.rows.length,3)
assert.equal(sample.rows[0].module,'$0001')
assert.equal(sample.rows[1].unit,'°C')
assert.equal(sample.rows[1].module,'')
assert.equal(sample.rows[2].status,'Fail')
const output=csv(sample.rows)
assert.ok(output.includes('"Sensor B","$12 Test","2.01","V","0","1","Fail"'))
assert.ok(output.includes('"TEMP","15","°C"'))
assert.ok(!output.includes('undefined'))
assert.ok(csv([{name:'A"B',value:'=1',min:'-2'}]).includes('"A""B","\'=1","","-2"'))
// The same wire structure with different labels, module, units and values.
const renamed=parse(Buffer.from('\b\b1Gerät\r\n$AB \tProtokoll\r\n\b\b1Messungen\r\n\b\b2Druck(kPa)  40\r\n\b\b2Druck(kPa)  45\r\n\b\b1Prüfungen\r\n\b\b2Bank X\r\n\b\b3Test 9\r\nStrom(mA)\r\nIst \t-3,0\r\nUnten \t-5\r\nOben \t10\r\nBefund \tBestanden\x07\x07','latin1'))
assert.equal(renamed.groups.length,2)
assert.deepEqual(renamed.rows.at(-1),{report:1,module:'$AB',section:'Prüfungen',group:'Bank X',name:'Test 9',value:'-3,0',unit:'mA',min:'-5',max:'10',status:'Bestanden'})
assert.equal(renamed.rows[2].unit,'kPa')
const unknown=parse(Buffer.from('\b\b1Other\r\n\b\b2Standalone\r\n\b\b3Detail\r\nExtra \tword\x07\x07'))
assert.deepEqual(unknown.rows.map(r=>r.value),['Detail','word'])
assert.equal(unknown.rows[1].group,'Standalone')
const slots=Buffer.from('\0'+[1,2,3].map(n=>'\x1dR'+n+'\r\n\b\b1\r\nTitle\r\nNo readings\x07\x07').join(''))
const empty=parse(slots)
assert.equal(empty.complete,true)
assert.deepEqual(empty.rows.map(row=>row.slot),[1,2,3])
assert.equal(empty.groups.length,0)
assert.equal(slots[0],0)

for(const noise of ['\r\n','\xff','\0\xff\r\n']){
 const raw=Buffer.from(noise+'\x1dR1\b\b1First\x07\x07'+noise+'\x1dR2\b\b1Second\x07\x07','latin1')
 const parsed=parse(raw)
 assert.deepEqual(parsed.rows.map(r=>[r.slot,r.value]),[[1,'First'],[2,'Second']])
 assert.equal(findSlotStart(raw,raw.indexOf(7)+2),raw.lastIndexOf(29))
}
assert.equal(findSlotStart(Buffer.from(' '.repeat(16)+'\x1dR3'),0),16)
assert.equal(findSlotStart(Buffer.from(' '.repeat(17)+'\x1dR3'),0),-1)
assert.equal(findSlotStart(Buffer.from('\x1dR4'),0),-1)
assert.equal(csvCell('-3,0'),'"-3,0"')
assert.equal(csvCell('+12.5'),'"+12.5"')
assert.equal(csvCell('=1+1'),'"\'=1+1"')
assert.equal(csvCell(' -2+1'),'"\' -2+1"')
assert.equal(parse(Buffer.from('\b\b1A\x81\x8d\x8f\x90\x9dB','latin1')).rows[0].value,'AB')

const capture=readFileSync(new URL('./test/fixtures/export-populated.bin',import.meta.url))
const populated=parse(capture)
assert.equal(populated.complete,true)
const {slot,frame,descriptor,value,unit}=populated.rows[4]
assert.deepEqual([slot,frame,descriptor,value,unit],[3,2,19,'1234','/min'])

let seed=509
function randomByte(){
 seed=(Math.imul(seed,1664525)+1013904223)>>>0
 return seed>>>24
}
for(let i=0;i<5000;i++)parse(Uint8Array.from({length:randomByte()},randomByte))
const large=Buffer.alloc(1024*1024,'\b\b2RPM(/min)  810\r\n')
const start=performance.now()
assert.ok(parse(large).rows.length>50000)
const duration=performance.now()-start
assert.ok(duration<1000,'1 MiB report took '+duration+' ms')
console.log('Report format checks passed in '+Math.round(duration)+' ms for 1 MiB')

const stamp=new Date(2026,11,20,9,5)
assert.equal(downloadName(stamp,'csv'),'MS509-2026-12-20-0905.csv')
assert.equal(downloadName(stamp,'csv',2),'MS509-2026-12-20-0905-slot2.csv')
const readings=Array.from({length:2100},(_,i)=>({value:String(i)}))
assert.deepEqual(rowsToAppend(1990,readings),{append:readings.slice(1990,2000),truncated:true})
assert.deepEqual(rowsToAppend(2000,readings),{append:[],truncated:true})
assert.deepEqual(rowsToAppend(1,readings.slice(0,2),2),{append:[readings[1]],truncated:false})
assert.equal(singleSlot(populated.rows),undefined)
assert.equal(singleSlot(populated.rows.slice(0,2)),1)
assert.equal(singleSlot(report.rows),undefined)
const partial=parse(Buffer.from('\b\b1Live\b\b2RPM  810\b\b2RPM  92'))
const full=parse(Buffer.from('\b\b1Live\b\b2RPM  810\b\b2RPM  920'))
assert.equal(unchangedRows(partial.rows,full.rows,2),1)
assert.equal(unchangedRows(full.rows,[],2),0)

execFileSync(process.execPath,['test/reports-page.mjs'],{stdio:'inherit'})
