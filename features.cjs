'use strict';
// Independent lab feature policy, not a physical panel driver or an FFS wire implementation.
const {Session}=require('./session.cjs');
const need=(ok,m)=>{if(!ok)throw Error(m)};
const int=(n,min,max)=>Number.isInteger(n)&&n>=min&&n<=max;
const sides=mask=>{need([1,2,3].includes(mask),'invalid target mask');return [1,2].filter(s=>mask&s)};
class FeatureLab{
 constructor(session=new Session()){
  this.session=session;this.settings={1:this.fresh(1),2:this.fresh(2)};this.cursor=0;this.events=[];this.lastInput={1:null,2:null};
 }
 fresh(side){return {epoch:this.session.lens(side).epoch,brightness:15,blankUntil:0,generation:0}}
 sync(side){const l=this.session.lens(side);if(this.settings[side].epoch!==l.epoch){this.settings[side]=this.fresh(side);this.lastInput[side]=null}const s=this.settings[side];if(s.blankUntil&&s.blankUntil<=this.session.now)s.blankUntil=0;return s}
 emit(type,data={}){const e={cursor:++this.cursor,time:this.session.now,type,...data};this.events.push(e);if(this.events.length>256)this.events.shift();return {...e}}
 validate(mask){const selected=sides(mask);need(!this.session.active&&!this.session.encoding,'session busy');for(const side of selected){const l=this.session.lens(side);need(l.online&&l.ready,'lens not ready')}return selected}
 brightness(mask,value){need(int(value,0,15),'invalid brightness');const selected=this.validate(mask);for(const side of selected)this.sync(side).brightness=value;return this.emit('virtual-brightness',{mask,value})}
 blank(mask,leaseMs=15000){need(int(leaseMs,1,15000),'blank lease must be 1..15000ms');const selected=this.validate(mask);
  for(const side of selected){const s=this.sync(side);s.blankUntil=this.session.now+leaseMs;const generation=++s.generation,epoch=s.epoch;this.session.schedule(leaseMs,()=>{const now=this.settings[side];if(this.session.lens(side).epoch!==epoch||now.generation!==generation)return;now.blankUntil=0;this.emit('blank-expired',{side})})}
  return this.emit('virtual-blank',{mask,leaseMs})
 }
 restore(mask){const selected=this.validate(mask);for(const side of selected){const s=this.sync(side);s.generation++;s.blankUntil=0}return this.emit('virtual-restore',{mask})}
 status(){return {time:this.session.now,scope:'virtual-presentation-only',lenses:Object.fromEntries([1,2].map(side=>{const l=this.session.lens(side),s=this.sync(side);return [side,{online:l.online,ready:l.ready,brightness:s.brightness,blank:s.blankUntil>this.session.now,leaseRemaining:Math.max(0,s.blankUntil-this.session.now),electricalPower:'not-modeled'}]}))}}
 capture(side,kind='visible'){
  need([1,2].includes(side)&&['raw','visible'].includes(kind),'invalid capture');
  const l=this.session.lens(side),s=this.sync(side),p=l.screen.displayed.slice();
  // Offline may still show stale pixels; this lab does not infer physical panel power.
  if(kind==='visible'){if(s.blankUntil>this.session.now)p.fill(0);else for(let i=0;i<p.length;i++)p[i]=Math.floor(p[i]*s.brightness/15)}
  return {side,kind,width:l.screen.w,height:l.screen.h,time:this.session.now,pixels:p,stale:!l.online||!l.ready,physical:false}
 }
 input(side,{sequence,kind,epoch}){
  need([1,2].includes(side)&&int(sequence,0,65535)&&['tap','doubleTap','swipeForward','swipeBack','hold'].includes(kind),'invalid virtual input');
  const l=this.session.lens(side);this.sync(side);need(l.online&&l.ready&&epoch===l.epoch,'stale or disconnected input');
  const previous=this.lastInput[side];if(previous!==null){const delta=(sequence-previous+65536)%65536;if(delta===0||delta>=32768)return null}
  this.lastInput[side]=sequence;return this.emit('virtual-input',{side,sequence,kind,epoch})
 }
 eventsSince(cursor=0){need(int(cursor,0,this.cursor),'invalid event cursor');return {gap:this.events.length>0&&cursor<this.events[0].cursor-1,cursor:this.cursor,events:this.events.filter(e=>e.cursor>cursor).map(e=>({...e}))}}
}
module.exports={FeatureLab};
