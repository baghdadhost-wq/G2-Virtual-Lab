// SPDX-License-Identifier: GPL-3.0-only
const test=require('node:test'),a=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),ts=require('typescript');
const {cropForPng,captureCompanionPng}=require('../.test-build/app/graphics/extended-capture.js');
const p=Uint8Array.from([0,16,32,48,64,80,96,112,128,144,160,176]);
test('exact crop with odd width',()=>a.deepEqual([...cropForPng(p,4,3,{x:1,y:1,width:3,height:2})],[80,96,112,144,160,176]));
test('padding beyond panel stays black',()=>a.deepEqual([...cropForPng(p,4,3,{x:-1,y:-1,width:3,height:3})],[0,0,0,0,0,16,0,64,80]));
test('wholly outside black',()=>a.deepEqual([...cropForPng(p,4,3,{x:9,y:9,width:2,height:2})],[0,0,0,0]));
test('geometry and short buffers rejected',()=>{for(const c of [{x:NaN,y:0,width:1,height:1},{x:0,y:0,width:2049,height:1},{x:0,y:0,width:1,height:0},{x:0,y:0,width:1.5,height:1}])a.throws(()=>cropForPng(p,4,3,c));a.throws(()=>cropForPng(p,3,3,{x:0,y:0,width:1,height:1}))});
test('privacy guard does not invoke save while locked',()=>{let n=0;a.equal(captureCompanionPng(false,()=>{n++;return 'x'}),'');a.equal(n,0);a.equal(captureCompanionPng(true,()=>{n++;return 'x'}),'x');a.equal(n,1)});
function method(file,name,context){
 const ast=ts.createSourceFile(file,fs.readFileSync(file,'utf8'),ts.ScriptTarget.Latest,true);
 const cls=ast.statements.find(n=>ts.isClassDeclaration(n)&&n.members.some(m=>m.name?.getText(ast)===name));
 const source=cls.members.find(m=>m.name?.getText(ast)===name).getText(ast);
 const code=ts.transpileModule('class Harness { '+source+' }; globalThis.Harness=Harness;', {compilerOptions:{target:ts.ScriptTarget.ES2020}}).outputText;
 return new (vm.runInNewContext(code+';Harness',context))()
}
function captureHarness(file){
 let encoded=null,written=null,raw=0;
 const h=method(file,'saveScreenshot',{cropForPng,fromData:x=>x,toData:x=>x,FaceclawKitIosProtocol:{new:()=>({pngDataWidthHeight:(pixels,w,h)=>{encoded={pixels:[...pixels],w,h};return 'PNG'}})},File:{fromPath:()=>({writeSync:x=>{written=x}})},knownFolders:{documents:()=>({path:'/private'})},path:{join:(a,b)=>a+'/'+b},timestamp:()=>1});
 h.compositor={width:4,height:3,composite:()=>p};
 h.communicator={previewComposite:()=>({pixels:p,width:4,height:3}),screenshotPng:()=>{raw++;return 'RAW'}};
 return {h,encoded:()=>encoded,written:()=>written,raw:()=>raw}
}
for(const file of ['app/native/preview-display.ios.ts','app/native/faceclaw-communicator.ios.ts'])test('actual patched method crop '+file,()=>{const c=captureHarness(file);a.match(c.h.saveScreenshot({x:1,y:1,width:3,height:2}),/screen-1\.png$/);a.deepEqual(c.encoded(),{pixels:[80,96,112,144,160,176],w:3,h:2});a.equal(c.written(),'PNG')});
test('connected full frame preserves original native encoder',()=>{const c=captureHarness('app/native/faceclaw-communicator.ios.ts');c.h.saveScreenshot();a.equal(c.raw(),1);a.equal(c.written(),'RAW')});
test('connected missing frame does not write',()=>{const c=captureHarness('app/native/faceclaw-communicator.ios.ts');c.h.communicator.previewComposite=()=>null;a.equal(c.h.saveScreenshot({x:0,y:0,width:1,height:1}),'');a.equal(c.written(),null)});
test('controller blocks inactive and locked, forwards crop only on request',()=>{
 const h=method('app/g2/ios-preview-controller.ts','exportCompanionPng',{captureCompanionPng,phonePreviewCrop:()=>({x:1,y:1,width:2,height:2})});
 let calls=[];h.display={saveScreenshot:c=>{calls.push(c);return 'path'}};h.glance={screenRect:()=>null};h.active=false;
 a.equal(h.exportCompanionPng(true),'');h.active=true;h.phoneLocked=true;a.equal(h.exportCompanionPng(true),'');h.phoneLocked=false;h.glassesLocked=true;a.equal(h.exportCompanionPng(false),'');a.equal(calls.length,0);
 h.glassesLocked=false;a.equal(h.exportCompanionPng(false),'path');a.equal(calls[0],undefined);a.equal(h.exportCompanionPng(true),'path');a.equal(calls[1].width,2)
});
test('native snapshot dimensions are from its own composite, and menu keeps original action',()=>{const s=fs.readFileSync('native/kotlin/shared/src/iosMain/kotlin/com/faceclaw/app/IosTextureApi.kt','utf8');a.match(s,/val width: Int = composite.width/);a.match(s,/val height: Int = composite.height/);const ui=fs.readFileSync('app/phone-ui/main-page.ios.ts','utf8');for(const t of ['Take screenshot','Export full composite PNG','Export preview crop PNG','Record screen'])a.ok(ui.includes(t))});
