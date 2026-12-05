/* G2 Virtual Lab v0.1 — behavioral test double, not Even firmware or BLE wire protocol. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.G2Lab=api;})(typeof globalThis==='object'?globalThis:this,function(){
'use strict';
class Lab {
 constructor(){this.reset()}
 reset(){this.time=0;this.sequence=0;this.log=[];this.mode='faceclaw';this.page=0;this.pages=['المسؤولية المدنية\nالخطأ والضرر والعلاقة السببية','الركن الأول: الخطأ\nالإخلال بالتزام قانوني','الركن الثاني: الضرر\nالضرر المادي والمعنوي'];this.lenses={left:this.makeLens(),right:this.makeLens()};this.record('reset');return this}
 makeLens(){return {connected:false,enabled:true,brightness:80,battery:100,frame:'',seq:0,dropNext:false,delay:0}}
 record(event,data={}){this.log.push({time:this.time,event,...data});if(this.log.length>500)this.log.shift()}
 lens(side){if(!['left','right'].includes(side))throw Error('invalid lens');return this.lenses[side]}
 connect(side){const l=this.lens(side);if(l.battery===0){this.record('connect-rejected',{side});return false}l.connected=true;this.record('connected',{side});return true}
 disconnect(side){this.lens(side).connected=false;this.record('disconnected',{side})}
 setEnabled(side,value){this.lens(side).enabled=Boolean(value);this.record('visibility',{side,value:Boolean(value)})}
 setBrightness(side,value){if(!Number.isFinite(value)||value<0||value>100)throw Error('invalid brightness');this.lens(side).brightness=value}
 setBattery(side,value){if(!Number.isFinite(value)||value<0||value>100)throw Error('invalid battery');const l=this.lens(side);l.battery=value;if(value===0)this.disconnect(side)}
 setMode(mode){if(!['stock','faceclaw'].includes(mode))throw Error('invalid mode');this.mode=mode;this.record('mode',{mode})}
 dimensions(){return this.mode==='stock'?[576,288]:[640,480]}
 send(text,targets=['left','right']){if(typeof text!=='string'||text.length>20000)throw Error('invalid text');if(!Array.isArray(targets)||!targets.length||new Set(targets).size!==targets.length)throw Error('invalid targets');targets.forEach(s=>this.lens(s));const seq=++this.sequence;const results={};for(const side of targets){const l=this.lens(side);this.time+=l.delay;if(!l.connected){results[side]='offline'}else if(l.dropNext){l.dropNext=false;results[side]='timeout'}else{l.frame=text;l.seq=seq;results[side]='ack'}this.record('send',{side,seq,result:results[side]})}return {seq,results,ok:Object.values(results).every(x=>x==='ack')}}
 showPage(delta=0){this.page=Math.max(0,Math.min(this.pages.length-1,this.page+delta));return this.send(this.pages[this.page])}
 visible(side){const l=this.lens(side);return l.enabled&&l.battery>0&&l.brightness>0?l.frame:''}
 snapshot(){return JSON.parse(JSON.stringify({time:this.time,mode:this.mode,dimensions:this.dimensions(),lenses:this.lenses,log:this.log}))}
}
return {Lab};});
