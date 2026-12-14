export function publicPage(pathname){
 return pathname==='/'||/^\/class(?:\/[A-Za-z0-9_]{1,15})?\/?$/.test(pathname);
}

export function entryRoute(pathname){
 const path=pathname.replace(/\/+$/,'')||'/';
 return ['/sign-in', '/sign-up', '/sso-callback'].includes(path)?'/create':pathname;
}
