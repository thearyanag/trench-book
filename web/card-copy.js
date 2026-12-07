export const CARD_HEADLINES={
 "cover": [
  "2026",
  "ON",
  "RECORD."
 ],
 "soulmate": [
  "COULDN’T",
  "QUIT",
  "{token}."
 ],
 "top-five": [
  "THE",
  "MOST",
  "TRADED."
 ],
 "returning": [
  "BACK FOR",
  "MORE."
 ],
 "conviction": [
  "DIDN’T",
  "BLINK."
 ],
 "breakthrough": [
  "THE TRADE",
  "THAT",
  "PAID."
 ],
 "small-position": [
  "SMALL SIZE.",
  "BIG",
  "PRINT."
 ],
 "clean-exit": [
  "SOLD THE",
  "TOP."
 ],
 "ran-after": [
  "SOLD TOO",
  "SOON."
 ],
 "drawdown": [
  "EXITED",
  "BEFORE",
  "THE NUKE."
 ],
 "eras": [
  "MORE THAN",
  "ONE ERA."
 ],
 "unusual-day": [
  "{day}",
  "WENT",
  "SIDEWAYS."
 ],
 "hours": [
  "PEAK",
  "HOURS:",
  "{hour}."
 ],
 "opening-trade": [
  "FIRST",
  "CLICK:",
  "{token}."
 ],
 "best-call": [
  "CALLED",
  "IT."
 ],
 "thesis": [
  "CALLED",
  "IT."
 ],
 "reciprocal": [
  "IN YOUR",
  "ORBIT."
 ],
 "changed": [
  "DIFFERENT",
  "TEMPO."
 ],
 "summary": [
  "2026",
  "ON",
  "RECORD."
 ]
};
export function cardHeadline(kind,values={}){
 return (CARD_HEADLINES[kind]||[]).map(line=>line.replace(/\{(\w+)\}/g,(_,key)=>values[key]??''));
}
