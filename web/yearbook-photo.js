// Clerk can proxy X's 48px thumbnail. Only upgrade the known public avatar
// path, and keep the original URL for other providers or a failed X request.
export function yearbookPhoto(url){
 if(typeof url!=='string'||!/^https:\/\/img\.clerk\.com\/[A-Za-z0-9._~%/=-]+$/.test(url))return null;
 const original={src:url};
 try{
  const encoded=new URL(url).pathname.slice(1).replace(/-/g,'+').replace(/_/g,'/');
  const proxy=JSON.parse(atob(encoded));
  if(proxy?.type==='proxy'&&typeof proxy.src==='string'&&
    /^https:\/\/pbs\.twimg\.com\/profile_images\/\d+\/[A-Za-z0-9_-]+_normal\.(?:jpe?g|png|webp)$/i.test(proxy.src)){
   return {src:proxy.src.replace(/_normal\./i,'_400x400.'),fallback:url};
  }
 }catch{/* Uploaded images and other Clerk URL formats use the original. */}
 return original;
}
