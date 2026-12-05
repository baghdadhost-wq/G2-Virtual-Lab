'use strict';
// Declarative lab-only apps. No eval, native code, network, filesystem, or FFS package compatibility.
const {Session}=require('./session.cjs');
const {FeatureLab}=require('./features.cjs');
const LIMITS=Object.freeze({packages:32,listed:12,packageBytes:6144,stateBytes:4096,checkpointFile:262144,pages:16,abi:1});
const need=(x,m)=>{if(!x)throw Error(m)};
const integer=(v,a,b)=>Number.isInteger(v)&&v>=a&&v<=b;
const obj=v=>v!==null&&typeof v==='object'&&!Array.isArray(v);
const keys=(v,allowed)=>obj(v)&&Object.keys(v).every(k=>allowed.includes(k));
const size=v=>new TextEncoder().encode(JSON.stringify(v)).length;
const copy=v=>JSON.parse(JSON.stringify(v));
const idok=v=>typeof v==='string'&&/^[a-z0-9][a-z0-9-]{0,31}$/.test(v);
const label=v=>typeof v==='string'&&/^[A-Za-z0-9 ._-]{1,24}$/.test(v);
function validatePackage(p){
 need(keys(p,['format','abi','id','version','name','pages'])&&p.format==='g2-lab-app/1'&&p.abi===LIMITS.abi&&idok(p.id)&&integer(p.version,1,65535)&&label(p.name),'invalid package identity or ABI');
 need(Array.isArray(p.pages)&&integer(p.pages.length,1,LIMITS.pages),'invalid pages');
 for(const page of p.pages)need(keys(page,['title','level'])&&label(page.title)&&integer(page.level,1,15),'invalid declarative page');
 need(size(p)<=LIMITS.packageBytes,'package exceeds byte limit');return copy(p)
}
function validateState(s,p){need(keys(s,['page','count'])&&integer(s.page,0,p.pages.length-1)&&integer(s.count,0,999999)&&size(s)<=LIMITS.stateBytes,'invalid checkpoint');return copy(s)}
const glyphs={
 A:[14,17,17,31,17,17,17],B:[30,17,17,30,17,17,30],C:[14,17,16,16,16,17,14],D:[30,17,17,17,17,17,30],E:[31,16,16,30,16,16,31],F:[31,16,16,30,16,16,16],G:[14,17,16,23,17,17,15],H:[17,17,17,31,17,17,17],I:[31,4,4,4,4,4,31],J:[7,2,2,2,18,18,12],K:[17,18,20,24,20,18,17],L:[16,16,16,16,16,16,31],M:[17,27,21,21,17,17,17],N:[17,25,21,19,17,17,17],O:[14,17,17,17,17,17,14],P:[30,17,17,30,16,16,16],Q:[14,17,17,17,21,18,13],R:[30,17,17,30,20,18,17],S:[15,16,16,14,1,1,30],T:[31,4,4,4,4,4,4],U:[17,17,17,17,17,17,14],V:[17,17,17,17,17,10,4],W:[17,17,17,21,21,21,10],X:[17,17,10,4,10,17,17],Y:[17,17,10,4,4,4,4],Z:[31,1,2,4,8,16,31],
 0:[14,17,19,21,25,17,14],1:[4,12,4,4,4,4,14],2:[14,17,1,2,4,8,31],3:[30,1,1,14,1,1,30],4:[2,6,10,18,31,2,2],5:[31,16,16,30,1,1,30],6:[14,16,16,30,17,17,14],7:[31,1,2,4,8,8,8],8:[14,17,17,14,17,17,14],9:[14,17,17,15,1,1,14],'-':[0,0,0,31,0,0,0],'_':[0,0,0,0,0,0,31],'.':[0,0,0,0,0,12,12],' ':[0,0,0,0,0,0,0]
};
function raster(w,h,view){
 const p=new Uint8Array(w*h),scale=Math.max(1,Math.min(3,Math.floor(w/144),Math.floor(h/72))),line=9*scale;
 function rect(x,y,ww,hh,v){for(let yy=Math.max(0,y);yy<Math.min(h,y+hh);yy++)p.fill(v,yy*w+Math.min(w,Math.max(0,x)),yy*w+Math.min(w,Math.max(0,x+ww)))}
 function text(str,x,y,v){for(const ch of String(str).toUpperCase()){if(x+5*scale>w)break;const g=glyphs[ch]||glyphs[' '];for(let yy=0;yy<7;yy++)for(let xx=0;xx<5;xx++)if(g[yy]&(16>>xx))rect(x+xx*scale,y+yy*scale,scale,scale,v);x+=6*scale}}
 text(view.title,scale,scale,15);
 if(view.mode==='home'){const room=Math.max(1,Math.floor((h-line*2)/line)),start=Math.max(0,Math.min(view.selection,view.names.length-room));if(!view.names.length)text('NO APPS',scale,line+scale,8);for(let i=start;i<Math.min(view.names.length,start+room);i++){let y=(i-start+1)*line+scale;if(i===view.selection)rect(0,y-scale,w,line,3);text(view.names[i],scale,y,i===view.selection?15:10)}}
 else{ text(view.pageTitle,scale,line+scale,view.level);text('PAGE '+(view.page+1)+'-'+view.total,scale,line*2+scale,10);text('COUNT '+view.count,scale,line*3+scale,12);rect(scale,Math.max(0,h-4*scale),Math.max(1,Math.floor((w-2*scale)*(view.page+1)/view.total)),2*scale,view.level)}
 return p
}
const word=n=>[n&255,(n>>8)&255];
function frames(p,w,h){const result=[];for(let y=0;y<h;y+=16){const rows=Math.min(16,h-y),end=(y+rows)*w,rle=[];for(let i=y*w;i<end;){const v=p[i];let n=1;while(i+n<end&&p[i+n]===v&&n<65535)n++;if(n<=15)rle.push(n*16+v);else if(n<=255)rle.push(v,n);else rle.push(v,0,...word(n));i+=n}const c=[1,0,1,0,0,...word(y),...word(w),...word(rows),...rle];result.push(Uint8Array.from([26,1,0,...word(c.length),...c]))}result.push(Uint8Array.of(28));return result}
class AppLab{
 constructor(session=new Session()){
  need(session.constructor===Session,'app lab requires synchronous virtual Session');
  this.session=session;this.features=new FeatureLab(session);this.packages=new Map();this.listed=[];this.states=new Map();this.active=null;this.selection=0;this.blocked=null;this.lastEpochs=this.epochs()
 }
 epochs(){return [1,2].map(s=>this.session.lens(s).epoch)}
 ready(){need(!this.session.active&&[1,2].every(s=>this.session.lens(s).online&&this.session.lens(s).ready),'both virtual lenses must be ready')}
 guard(){need(!this.blocked,'paired recovery required');if(this.epochs().some((e,i)=>e!==this.lastEpochs[i])){this.blocked={epochs:this.lastEpochs.slice(),reason:'connection epoch changed'};throw Error('paired recovery required')}this.ready()}
 idle(){need(this.active===null,'exit active app first');this.guard()}
 install(p){this.idle();p=validatePackage(p);const old=this.packages.get(p.id);need(!old||p.version>old.version,'version must increase');need(old||this.packages.size<LIMITS.packages,'package catalog full');this.packages.set(p.id,p);if(old)this.states.delete(p.id);return p.id}
 list(id,enabled=true){this.idle();need(this.packages.has(id)&&typeof enabled==='boolean','invalid catalog request');const exists=this.listed.includes(id);if(enabled&&!exists){need(this.listed.length<LIMITS.listed,'on-glass catalog full');this.listed.push(id)}else if(!enabled&&exists)this.listed=this.listed.filter(x=>x!==id);this.selection=Math.min(this.selection,Math.max(0,this.listed.length-1))}
 remove(id){this.idle();need(this.packages.has(id),'unknown package');this.list(id,false);this.packages.delete(id);this.states.delete(id)}
 view(id=this.active,state=null,selection=this.selection){if(id===null)return {mode:'home',title:'APPS',selection,names:this.listed.map(i=>this.packages.get(i).name)};const p=this.packages.get(id),s=state||this.states.get(id)||{page:0,count:0};return {mode:'app',title:p.name,pageTitle:p.pages[s.page].title,level:p.pages[s.page].level,page:s.page,count:s.count,total:p.pages.length}}
 render(view,recovering=false){
  if(recovering)this.ready();else this.guard();
  const s=this.session,epoch=this.epochs(),p=raster(s.width,s.height,view);
  try{for(const command of frames(p,s.width,s.height)){const id=s.send(command,3);s.advance(Math.min(30,s.timeout));if(s.active)s.advance(s.timeout);need(s.last?.id===id&&s.last.result[1]==='ack'&&s.last.result[2]==='ack'&&this.epochs().every((e,i)=>e===epoch[i]),'paired display not confirmed')}
   need([1,2].every(side=>s.lens(side).screen.displayed.every((v,i)=>v===p[i])),'paired pixels differ');
   this.lastEpochs=epoch;return true
  }catch(e){this.blocked={epochs:epoch,reason:e.message};throw Error('paired recovery required: '+e.message)}
 }
 home(){this.guard();this.render(this.view(null));this.active=null}
 launch(id){this.idle();need(this.listed.includes(id),'app not listed');const p=this.packages.get(id),state=validateState(this.states.get(id)||{page:0,count:0},p);this.render(this.view(id,state));this.active=id;this.states.set(id,state)}
 gesture(side,event){
  this.guard();const e=this.features.input(side,event);if(!e)return false;
  if(this.active===null){if(e.kind==='tap'&&this.listed.length){this.launch(this.listed[this.selection]);return true}
   if(e.kind==='swipeForward'||e.kind==='swipeBack'){const next=Math.max(0,Math.min(this.listed.length-1,this.selection+(e.kind==='swipeForward'?1:-1)));this.render(this.view(null,null,next));this.selection=next;return true}return false}
  if(e.kind==='hold'){this.home();return true}
  const id=this.active,p=this.packages.get(id),s=copy(this.states.get(id));if(e.kind==='swipeForward'||e.kind==='swipeBack')s.page=Math.max(0,Math.min(p.pages.length-1,s.page+(e.kind==='swipeForward'?1:-1)));else if(e.kind==='tap')s.count=Math.min(999999,s.count+1);else if(e.kind==='doubleTap')s.count=0;else return false;
  this.render(this.view(id,s));this.states.set(id,validateState(s,p));return true
 }
 recover(){need(this.blocked,'no recovery needed');this.ready();need(this.epochs().every((e,i)=>e!==this.blocked.epochs[i]),'reset both virtual lenses first');this.render(this.view(null),true);this.active=null;this.blocked=null}
 export(){return {format:'g2-lab-checkpoint/1',packages:[...this.packages.values()].map(copy),listed:[...this.listed],states:[...this.states].map(([id,state])=>({id,version:this.packages.get(id).version,state:copy(state)}))}}
 import(text){
  this.idle();need(typeof text==='string'&&text.length<=LIMITS.checkpointFile&&new TextEncoder().encode(text).length<=LIMITS.checkpointFile,'checkpoint file limit');
  const data=JSON.parse(text);need(keys(data,['format','packages','listed','states'])&&data.format==='g2-lab-checkpoint/1'&&Array.isArray(data.packages)&&data.packages.length<=LIMITS.packages&&Array.isArray(data.listed)&&data.listed.length<=LIMITS.listed&&Array.isArray(data.states)&&data.states.length<=LIMITS.packages,'invalid checkpoint file');
  const p=new Map(),states=new Map();for(const raw of data.packages){const app=validatePackage(raw);need(!p.has(app.id),'duplicate package');p.set(app.id,app)}
  need(new Set(data.listed).size===data.listed.length&&data.listed.every(id=>p.has(id)),'invalid listed apps');
  for(const item of data.states){need(keys(item,['id','version','state'])&&p.has(item.id)&&!states.has(item.id)&&item.version===p.get(item.id).version,'checkpoint version mismatch');states.set(item.id,validateState(item.state,p.get(item.id)))}
  this.packages=p;this.listed=[...data.listed];this.states=states;this.selection=0;
 }
 status(){if(!this.blocked&&this.epochs().some((e,i)=>e!==this.lastEpochs[i]))this.blocked={epochs:this.lastEpochs.slice(),reason:'connection epoch changed'};return {scope:'declarative virtual apps',active:this.active,selection:this.selection,blocked:this.blocked?copy(this.blocked):null,packages:[...this.packages.values()].map(p=>({id:p.id,name:p.name,version:p.version,listed:this.listed.includes(p.id)})),stateBytes:[...this.states.values()].reduce((n,s)=>n+size(s),0),packageBytes:[...this.packages.values()].reduce((n,p)=>n+size(p),0),view:this.view()}}
}
module.exports={AppLab,validatePackage,LIMITS,raster};
