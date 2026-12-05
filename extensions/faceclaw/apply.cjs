'use strict';
const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process');
const PIN='9d8d25092fed24c700c5b55da09f3251a8a2090e';
function replaceOnce(s,a,b){if(s.split(a).length!==2)throw Error('Missing or ambiguous patch anchor: '+a.slice(0,100));return s.replace(a,b)}
function apply(root){
 root=fs.realpathSync(root);
 const git=(...args)=>cp.execFileSync('git',['-C',root,...args],{encoding:'utf8'}).trim();
 if(git('rev-parse','HEAD')!==PIN||git('status','--porcelain')!=='')throw Error('Clean exact upstream checkout required');
 const changes=new Map();
 function edit(file,fn){const p=path.join(root,file);changes.set(p,fn(fs.readFileSync(p,'utf8')))}
 // Existing screenshot encoder is shared with upstream; only add the missing crop path.
 edit('app/native/preview-display.ios.ts',s=>{
  s=replaceOnce(s,'import { toData } from "./kotlin-data";','import { toData } from "./kotlin-data";\nimport { cropForPng } from "../graphics/extended-capture";');
  s=replaceOnce(s,'cropping is not supported on iOS.','optional crop retains black outside the panel.');
  return replaceOnce(s,'    if (crop) return "";\n    const png = FaceclawKitIosProtocol.new().pngDataWidthHeight(toData(this.compositor.composite()), this.compositor.width, this.compositor.height);',
   '    const width = this.compositor.width, height = this.compositor.height;\n    const pixels = this.compositor.composite();\n    const gray = crop ? cropForPng(pixels, width, height, crop) : pixels;\n    const png = FaceclawKitIosProtocol.new().pngDataWidthHeight(toData(gray), crop?.width ?? width, crop?.height ?? height);');
 });
 // Use one atomic native snapshot for dimensions and pixels, avoiding separate preview reads.
 edit('native/kotlin/shared/src/iosMain/kotlin/com/faceclaw/app/IosTextureApi.kt',s=>replaceOnce(s,'    val pixels: NSData = composite.gray.data()','    val pixels: NSData = composite.gray.data()\n    val width: Int = composite.width\n    val height: Int = composite.height'));
 edit('app/native/faceclaw-communicator.ios.ts',s=>{
  s=replaceOnce(s,'import { previewPixels } from "./ios-graphics";','import { previewPixels } from "./ios-graphics";\nimport { cropForPng } from "../graphics/extended-capture";\ndeclare const FaceclawKitIosProtocol: any;');
  s=replaceOnce(s,'Cropping is not supported on iOS.','Optional crop is from a single companion composite snapshot.');
  return replaceOnce(s,'    if (crop) return "";\n    const png = this.communicator.screenshotPng();',
  '    let png;\n    if (crop) {\n      const frame = this.communicator.previewComposite();\n      if (!frame) return "";\n      const gray = cropForPng(fromData(frame.pixels), Number(frame.width), Number(frame.height), crop);\n      png = FaceclawKitIosProtocol.new().pngDataWidthHeight(toData(gray), crop.width, crop.height);\n    } else {\n      png = this.communicator.screenshotPng();\n    }');
 });
 edit('app/g2/ios-preview-controller.ts',s=>{
  s=replaceOnce(s,"import { mirrorToPanelFraction, phonePreviewCrop } from './phone-preview-crop'","import { mirrorToPanelFraction, phonePreviewCrop } from './phone-preview-crop'\nimport { captureCompanionPng } from '../graphics/extended-capture'");
  return replaceOnce(s,'  private get display(): DisplayTarget | null { return this.communicator ?? this.previewTarget }',
  '  private get display(): DisplayTarget | null { return this.communicator ?? this.previewTarget }\n\n  /** Explicit export only; never capture while locked. This is the phone composite, not lens readback. */\n  exportCompanionPng(cropped: boolean): string {\n    return captureCompanionPng(this.active && !this.phoneLocked && !this.glassesLocked, () => {\n      const crop = cropped ? phonePreviewCrop(false, this.glance.screenRect()) : null;\n      return this.display?.saveScreenshot(crop ?? undefined) ?? \"\";\n    });\n  }');
 });
 edit('app/phone-ui/main-page.ios.ts',s=>replaceOnce(s,"    add('Record screen', null)",
  "    // Explicit opt-in, separate from the original mirror screenshot action.\n    for (const [label, cropped] of [['Export full composite PNG', false], ['Export preview crop PNG', true]] as const) {\n      add(label, () => {\n        try {\n          const file = controller.exportCompanionPng(cropped)\n          if (!file) { void Dialogs.alert({ title: 'Faceclaw', message: 'No unlocked composite available.', okButtonText: 'OK' }); return }\n          const share = UIActivityViewController.alloc().initWithActivityItemsApplicationActivities([NSURL.fileURLWithPath(file)], null)\n          if (share.popoverPresentationController) {\n            share.popoverPresentationController.sourceView = overflow.ios\n            share.popoverPresentationController.sourceRect = overflow.ios.bounds\n          }\n          page.ios.presentViewControllerAnimatedCompletion(share, true, null)\n        } catch (_) { void Dialogs.alert({ title: 'Faceclaw', message: 'Could not export composite PNG.', okButtonText: 'OK' }) }\n      })\n    }\n    add('Record screen', null)"));
 edit('tests/tsconfig.json',s=>replaceOnce(s,'    "../app/graphics/image.ts",','    "../app/graphics/image.ts",\n    "../app/graphics/extended-capture.ts",'));
 for(const [dest,source] of [['app/graphics/extended-capture.ts','extended-capture.ts'],['tests/extended-capture.test.cjs','extended-capture.test.cjs']]){
  const p=path.join(root,dest);if(fs.existsSync(p))throw Error('Refusing to overwrite '+dest);changes.set(p,fs.readFileSync(path.join(__dirname,source),'utf8'))
 }
 // All anchors and destinations validated before writing. Apply only to a disposable checkout.
 for(const [p,s] of changes)fs.writeFileSync(p,s);
 return changes.size;
}
if(require.main===module)console.log(JSON.stringify({patched:apply(process.argv[2]),pin:PIN}));
module.exports={apply,replaceOnce,PIN};
