export async function loadManifest(fetchImpl=fetch){
 const response=await fetchImpl('versions.json',{cache:'no-store'})
 if(!response.ok)throw Error('Firmware list unavailable. Reload the page.')
 return response.json()
}

export function visibleImages(manifest,hostname,native){
 return manifest.images.filter(image=>image.status==='stable'||
  (image.status==='test'&&(native||hostname==='127.0.0.1'||hostname==='localhost')))
}

export async function verify(bytes,image){
 const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('')
 if(bytes.length!==61056||digest!==image.sha256)throw Error('Image verification failed. Reload the page.')
}
