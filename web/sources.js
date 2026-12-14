// A paste is atomic. A conflict must never replace a previously selected account.
const platforms={
 fomo:{name:'Fomo',icon:'/assets/icons/fomo.png',host:'fomo.family'},
 pump:{name:'Pump',icon:'/assets/tokens/0e2a1a333827974c-75606756eae5.jpg',host:'pump.fun'},
 wallet:{name:'Solana',icon:'/assets/tokens/ba32e7ec36996a39-5f984450de85.webp'}
};
const kinds=Object.keys(platforms);

function walletAddress(value){
 if(value.length<32||value.length>44)return false;
 let n=0n;
 for(const ch of value){
  const digit='123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'.indexOf(ch);
  if(digit<0)return false;
  n=n*58n+BigInt(digit);
 }
 return (n?Math.ceil(n.toString(2).length/8):0)+value.match(/^1*/)[0].length===32;
}

export function parseSources(text,current={}){
 const result={...current};
 const parts=text.trim().split(/[\s,;]+/).filter(Boolean);
 if(!parts.length)throw Error('Paste a profile link or Solana address.');
 for(const [index,part] of parts.entries()){
  const match=part.match(/^(?:https:\/\/)?(?:www\.)?(fomo\.family|pump\.fun)\/profile\/@?([a-z0-9_][a-z0-9_.-]{0,63})\/?(?:[?#].*)?$/i);
  if(!match&&!walletAddress(part)){
   const where=parts.length>1?`Item ${index+1} · `:'';
   throw Error(where+'Use a full Fomo or Pump profile link or a Solana address.');
  }
  const kind=match?(match[1].toLowerCase()==='pump.fun'?'pump':'fomo'):'wallet';
  const value=match?`https://${platforms[kind].host}/profile/${match[2]}`:part;
  if(result[kind]&&result[kind]!==value)throw Error(kind==='wallet'?'Keep just one Solana wallet.':`Keep just one ${platforms[kind].name} profile.`);
  result[kind]=value;
 }
 return result;
}

const logo=kind=>`<img class="provider-logo" alt="" src="${platforms[kind].icon}">`;
export function sourceForm(){
 return `<form class="entry-form" id="source-form" novalidate>
  <p class="serif-line" id="source-intro">Add a <span>${logo('fomo')}Fomo</span> link, a <span>${logo('pump')}Pump</span> link or a Solana address. You can paste all three together.</p>
  <div id="entries"></div>
  <div id="new-entry">
   <textarea id="source-paste" aria-label="Profile links or Solana address" aria-describedby="form-error" rows="2" spellcheck="false" autocomplete="off" autocapitalize="none" placeholder="Paste links or wallet address"></textarea>
  </div>
  <button type="button" id="more-sources" class="journey-link"></button>
  <p class="flow-error" id="form-error" role="alert" hidden></p>
  <button type="submit" class="journey-button">MAKE MY TRENCHBOOK →</button>
  <p class="mono-note">READ-ONLY · NO WALLET SIGNING</p>
 </form>`;
}

export function wireSources(form,{draft,save,resolve,submit,enabled}){
 const find=s=>form.querySelector(s);
 const list=find('#entries'),error=find('#form-error'),input=find('textarea'),more=find('#more-sources'),button=find('[type=submit]');
 const entries=new Map();
 let expanded=false,sending=false,requestKey=crypto.randomUUID();
 const values=()=>Object.fromEntries([...entries].map(([kind,row])=>[kind,row.value]));
 function feedback(message){
  error.textContent=message;error.hidden=!message;
 }
 function update(){
  const n=entries.size,adding=!!input.value.trim();
  find('#new-entry').hidden=n>0&&!expanded;
  more.hidden=n===0||n===kinds.length;
  more.textContent=expanded?'Cancel':'+ Add another profile or wallet';
  button.disabled=!enabled||sending||(!adding&&(!n||[...entries.values()].some(row=>row.status!=='valid')));
  button.textContent=sending?'SAVING YOUR PLACE…':adding?'ADD TO MY ENTRY →':'MAKE MY TRENCHBOOK →';
  for(const control of form.querySelectorAll('textarea,button[type=button]'))control.disabled=sending||!enabled;
 }
 function changed(){
  requestKey=crypto.randomUUID();
  save(values());feedback('');update();
 }
 async function addRow(kind,value){
  const row=document.createElement('div');
  row.className='selected-source';
  row.innerHTML=`${logo(kind)}<b>${platforms[kind].name.toUpperCase()}</b><span role="status"></span><button type="button" aria-label="Remove ${platforms[kind].name}">×</button>`;
  const label=row.querySelector('span');
  label.textContent='Checking…';
  const entry={value,status:'checking'};entries.set(kind,entry);list.append(row);
  row.querySelector('button').onclick=()=>{
   entries.delete(kind);row.remove();changed();
   if(!find('#new-entry').hidden)input.focus();else more.focus();
  };
  try{
   const result=await resolve({kind,value});
   if(!form.isConnected||entries.get(kind)!==entry)return;
   label.textContent=result.label;label.title=value;entry.status='valid';
  }catch(e){
   if(!form.isConnected||entries.get(kind)!==entry)return;
   label.textContent=e.message||'Unable to find this profile.';
   row.classList.add('invalid');entry.status='invalid';
  }
  update();
 }
 function add(){
  let parsed;
  try{parsed=parseSources(input.value,values())}
  catch(e){feedback(e.message);input.focus();return}
  for(const [kind,value] of Object.entries(parsed))if(!entries.has(kind))void addRow(kind,value);
  input.value='';expanded=false;changed();
 }
 input.oninput=()=>{feedback('');update()};
 input.onpaste=event=>{
  const text=event.clipboardData?.getData('text/plain');if(!text)return;
  event.preventDefault();input.setRangeText(text,input.selectionStart,input.selectionEnd,'end');
  update();add();
 };
 input.onkeydown=event=>{if(event.key==='Enter'&&!event.shiftKey&&!event.isComposing){event.preventDefault();add()}};
 more.onclick=()=>{
  expanded=!expanded;input.value='';feedback('');update();if(expanded)input.focus();
 };
 form.onsubmit=async event=>{
  event.preventDefault();
  if(button.disabled||sending||!form.isConnected)return;
  if(input.value.trim()){add();return}
  sending=true;feedback('');update();
  try{await submit({...values(),timezone:Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC',requestKey})}
  catch(e){feedback(e.message)}
  finally{sending=false;if(form.isConnected)update()}
 };
 if(!enabled)feedback('Creation is not open for this beta yet. Your saved stories are still here.');
 else for(const kind of kinds){
  const raw=draft?.[kind];if(!raw||typeof raw!=='string')continue;
  // Earlier versions also saved bare handles in named fields.
  const url=kind==='wallet'||raw.includes('/')?raw:`https://${platforms[kind].host}/profile/${raw}`;
  try{const value=parseSources(url)[kind];if(value)void addRow(kind,value)}
  catch{input.value+=url+'\n';expanded=true}
 }
 update();
}
