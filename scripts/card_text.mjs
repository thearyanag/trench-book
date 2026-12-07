// Run the production renderer without a browser. No network or DOM is required.
import {renderCard} from '../web/cards.js';
let input='';
for await(const part of process.stdin)input+=part;
const model=JSON.parse(input),state={amounts:true,handle:true,timezone:model.period.timezone||'UTC'};
process.stdout.write(JSON.stringify(model.cards.map((card,index)=>({id:card.id,svg:renderCard(card,model,state,{index,total:model.cards.length})}))));
