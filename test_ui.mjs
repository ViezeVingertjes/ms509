import assert from 'node:assert/strict'
import {platformOf,adviceFor,shortHash,runningText,helperDeadline,installResult} from './docs/ui-state.mjs'

assert.equal(platformOf('Mozilla/5.0 (Linux; Android 14)'), 'Android')
assert.equal(platformOf('Mozilla/5.0 (X11; CrOS x86_64)'), 'ChromeOS')
for(const [ua,os] of [['Windows NT','Windows'],['X11; Linux','Linux'],['Macintosh','macOS'],['','Other']])
 assert.equal(platformOf(ua),os)
assert.equal(shortHash('1234567890abcdef'),'1234567890ab…')
assert.deepEqual(adviceFor({programming:true,native:true}).steps,[
 'Keep USB connected until the scanner stops responding.',
 'Unplug USB.',
 'Hold LEFT and plug USB back in.',
 'Choose Restore original firmware or reinstall.',
 'Try again on a stable connection.'
])
assert.deepEqual(adviceFor({declined:true}),{title:'Declined on the scanner',steps:[]})
assert.match(adviceFor({handshake:true}).steps[0],/^Stop here.*desktop option/)
const manifest={images:[{build:160,version:'2.0.0'}],legacyBuilds:{145:'1.1.1'}}
assert.equal(runningText(145,manifest),'Read My Car v1.1.1 running')
assert.equal(runningText(160,manifest),'Read My Car v2.0.0 running')
assert.match(runningText(null,manifest),/No reply.*already in PC mode.*Confirm the U12 chip/)
assert.equal(installResult({verified:true,build:160},manifest),'Verified: v2.0.0 installed')
assert.throws(()=>installResult({verified:false,build:160},manifest),/mismatch/)
assert.match(installResult({verified:null,build:160},manifest),/v2.0.0 is running/)
assert.doesNotMatch(installResult({},manifest),/Verified/)
const initial={phase:'transfer',count:0}
assert.equal(helperDeadline(initial,initial,20000,19999),20000)
assert.equal(helperDeadline(initial,{...initial,count:1},20000,19999),39999)
assert.equal(helperDeadline(initial,{phase:'prompt',count:0},20000,1000),41000)
assert.equal(helperDeadline(initial,{...initial,needsConfirmation:true},20000,1000),126000)
assert.throws(()=>helperDeadline(initial,initial,20000,20000),/helper stopped responding/)
const identifying={phase:'identify',count:0,build:null}
const entering={...identifying,build:160}
assert.equal(helperDeadline(identifying,entering,20000,1000),41000)
assert.equal(helperDeadline(entering,{...entering,phase:'prompt'},41000,35000),75000)
console.log('Flasher status, helper deadlines and recovery passed')
assert.match(installResult({verified:null,build:160},manifest,{checksum:true}),/Checksum unavailable/)
assert.doesNotMatch(installResult({verified:null,build:160},manifest,{checksum:true}),/disconnect/i)
assert.match(installResult({},manifest,{checksum:true}),/Checksum unavailable/)
