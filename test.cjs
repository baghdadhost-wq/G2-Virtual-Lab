const assert=require('node:assert/strict');const {Lab}=require('./core.js');let n=0;function t(name,fn){fn();console.log('PASS '+name);n++}function online(){const l=new Lab();l.connect('left');l.connect('right');return l}
t('default dimensions',()=>assert.deepEqual(new Lab().dimensions(),[640,480]));
t('stock dimensions',()=>{const l=new Lab();l.setMode('stock');assert.deepEqual(l.dimensions(),[576,288])});
t('Arabic text preserved',()=>{const l=online();assert.equal(l.send('المسؤولية المدنية').ok,true);assert.equal(l.visible('left'),'المسؤولية المدنية')});
t('independent target',()=>{const l=online();l.send('L',['left']);assert.equal(l.visible('right'),'');assert.equal(l.visible('left'),'L')});
t('blank one lens',()=>{const l=online();l.send('x');l.setEnabled('left',false);assert.equal(l.visible('left'),'');assert.equal(l.visible('right'),'x')});
t('restore visibility',()=>{const l=online();l.send('x');l.setEnabled('left',false);l.setEnabled('left',true);assert.equal(l.visible('left'),'x')});
t('offline partial result',()=>{const l=online();l.disconnect('right');assert.deepEqual(l.send('x').results,{left:'ack',right:'offline'})});
t('drop once and recover',()=>{const l=online();l.lenses.left.dropNext=true;assert.equal(l.send('x').ok,false);assert.equal(l.send('y').ok,true)});
t('zero battery prevents connect',()=>{const l=online();l.setBattery('left',0);assert.equal(l.connect('left'),false)});
t('simulated delay',()=>{const l=online();l.lenses.left.delay=500;l.send('x');assert.equal(l.time,500)});
t('page bounds',()=>{const l=online();l.showPage(-1);assert.equal(l.page,0);l.showPage(99);assert.equal(l.page,2)});
t('validation no partial mutation',()=>{const l=online();assert.throws(()=>l.send('x',['left','bad']));assert.equal(l.lenses.left.frame,'')});
t('snapshot isolated',()=>{const l=online();const s=l.snapshot();s.lenses.left.battery=0;assert.equal(l.lenses.left.battery,100)});
t('reset clears state',()=>{const l=online();l.send('x');l.reset();assert.equal(l.sequence,0);assert.equal(l.lenses.left.connected,false)});
console.log(`${n} tests passed`)
