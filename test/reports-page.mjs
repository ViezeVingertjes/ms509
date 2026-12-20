import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
class Element{
 constructor(tag){this.tag=tag}
 classList={add(){},remove(){},toggle(){}}
 children=[]
 textContent=''
 append(node){this.children.push(node);node.parent=this}
 remove(){if(this.parent)this.parent.children=this.parent.children.filter(x=>x!==this)}
 click(){globalThis.saved=this.download}
 all(tag){return [this,...this.children.flatMap(x=>x.all(tag))].filter(x=>x.tag===tag)}
}
const html=readFileSync('docs/reports.html','utf8')
const e=Object.fromEntries([...html.matchAll(/id="(.*?)"/g)].map(([,id])=>[id,new Element()]))
globalThis.window={};globalThis.document={body:new Element(),getElementById:id=>e[id],createElement:tag=>new Element(tag)}
const incoming=Uint8Array.of(0x1d,0x52,0x33)
const port={
 async open(){},async close(){},
 readable:new ReadableStream({start(controller){controller.enqueue(incoming);controller.close()}})
}
Object.defineProperty(navigator,'serial',{value:{requestPort:async()=>port}})
await import(process.cwd()+'/docs/reports.mjs')
const input='\x1dR2\b\b1Live'+('\b\b2\x1fBDRPM(/min)  810\r\n').repeat(2100)+'\x07\x07'
e.file.files=[new Blob([input])]
await e.file.onchange()
assert.equal(e.report.all('tr').length,2000)
assert.match(e.report.all('p')[0].textContent,/2,000/)
const first=e.report.all('tr')[0]
e.next.onclick()
assert.equal(e.report.all('tr')[0],first)
URL.createObjectURL=blob=>{globalThis.blob=blob;return 'blob:'}
// Browser cleanup timers need not keep this test process open.
const schedule=globalThis.setTimeout
globalThis.setTimeout=(fn,ms)=>schedule(fn,ms).unref()
e.csv.onclick()
assert.match(saved,/-slot2\.csv$/)
assert.equal((await blob.text()).trimEnd().split('\r\n').slice(1).length,2100)
// Receiving more data after a file import must preserve the imported prefix.
await e.connect.onclick()
e.raw.onclick()
assert.ok(Buffer.from(await blob.arrayBuffer()).equals(Buffer.concat([Buffer.from(input),incoming])))
e.clear.onclick()
assert.equal(e.report.all('tr').length,0)
console.log('Preview capped, CSV complete, clear passed')
