// Produce the same SVG cards with real font metrics, without a live browser or API.
import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';
const root=path.resolve(import.meta.dirname,'..');
const require=createRequire(path.resolve(process.argv[2]));
const fontkit=require('fontkit');
const fonts={
 'Baglore Display':fontkit.create(fs.readFileSync(path.join(root,'web/assets/fonts/BarlowCondensed-ExtraBold.ttf'))),
 'Baglore Sans':fontkit.create(fs.readFileSync(path.join(root,'web/assets/fonts/DM-Sans.ttf')))
};
const context={font:'500 18px "Baglore Sans"',measureText(value){
 const size=Number(this.font.match(/([\d.]+)px/)[1]);
 const family=this.font.includes('Baglore Display')?'Baglore Display':'Baglore Sans';
 let font=fonts[family];
 if(family==='Baglore Sans')font=font.getVariation({wght:Number(this.font.match(/^\d+/)?.[0]||500)});
 return {width:font.layout(String(value)).positions.reduce((sum,p)=>sum+p.xAdvance,0)*size/font.unitsPerEm};
}};
globalThis.document={createElement(){return {getContext(){return context}}}};
const {renderCard}=await import('../web/cards.js');
const model=JSON.parse(fs.readFileSync(path.join(root,'outputs/baglore-aryan-perplexity-2026-12-06/after.json')));
const ids=['cover','moment-7','fomo-thesis','fomo-toughest','summary'];
const state={amounts:true,handle:true,timezone:model.period.timezone};
process.stdout.write(JSON.stringify(ids.map(id=>{
 const card=model.cards.find(c=>c.id===id);
 return {id,kind:card.kind,title:card.title,svg:renderCard(card,model,state,{index:model.defaultSelection.indexOf(id),total:model.defaultSelection.length})};
})));
