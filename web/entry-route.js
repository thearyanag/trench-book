// Existing editions never decide where a fresh sign-in lands.
export function entryRoute(pathname){
 const path=pathname.replace(/\/+$/,'')||'/';
 return ['/', '/sign-in', '/sign-up', '/sso-callback'].includes(path)?'/create':pathname;
}
