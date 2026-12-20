export function platformOf(ua){
 if(/Android/.test(ua))return 'Android'
 if(/CrOS/.test(ua))return 'ChromeOS'
 if(/Windows/.test(ua))return 'Windows'
 if(/Linux/.test(ua))return 'Linux'
 if(/Macintosh/.test(ua))return 'macOS'
 return 'Other'
}

export function adviceFor({programming,declined,handshake,native}){
 if(declined)return {title:'Declined on the scanner',steps:[]}
 if(programming)return {title:'Scanner recovery',steps:[
  'Keep USB connected until the scanner stops responding.',
  'Unplug USB.',
  'Hold LEFT and plug USB back in.',
  'Choose Restore original firmware or reinstall.',
  'Try again on a stable connection.'
 ]}
 return {title:'Connection stopped',steps:[native?
  'Keep USB connected and check the helper terminal before taking further action.':handshake?
  'Stop here. If the scanner still shows PC mode, see the desktop option below.':
  'Check the recovery guide before retrying.']}
}

export const shortHash=hex=>hex.slice(0,12)+'…'

function versionOf(build,manifest){
 return manifest.images.find(image=>image.build===build)?.version??manifest.legacyBuilds[build]
}

export function runningText(build,manifest){
 if(build==null)return 'No reply. This can be stock firmware, v1.0/v1.1, a scanner already in PC mode, or not an MS509. Confirm the U12 chip before continuing.'
 const version=versionOf(build,manifest)
 return version?'Read My Car v'+version+' running':'Scanner replied with an unknown build.'
}

export function installResult({verified,build,version},manifest,image){
 if(verified===false)throw Error('Firmware mismatch. The installed build or checksum does not match the selected image.')
 version??=versionOf(build,manifest)
 if(verified&&version)return 'Verified: v'+version+' installed'
 if(image?.checksum){
  const reported=version?'Read My Car v'+version+' is running. ':''
  return reported+'Checksum unavailable. Leave the scanner at Home and check again.'
 }
 if(version)return 'Read My Car v'+version+' is running. You can disconnect USB.'
 return 'All 954 blocks acknowledged. Wait for the scanner to restart and check its menu.'
}

export const stalled='The helper stopped responding. Check the terminal.'
export function helperDeadline(previous,state,deadline,now){
 // The scanner can take 35 s to show a prompt and another 35 s to answer.
 const entering=state.phase==='identify'&&state.build!=null
 if(previous.phase!==state.phase||previous.count!==state.count||
    previous.needsConfirmation!==state.needsConfirmation||entering&&previous.build==null){
  if(state.needsConfirmation)return now+125000
  return now+(entering||state.phase==='prompt'?40000:20000)
 }
 if(now>=deadline)throw Error(stalled)
 return deadline
}
