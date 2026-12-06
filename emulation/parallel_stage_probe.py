"""Independent S02-S06 component qualification against public pinned inputs.

This is preparation for stage acceptance, not acceptance itself. No vendor
firmware, physical claims, production board changes, or private captures.
Only local tool-path/image adaptations in disposable copies are permitted.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
try:
    from . import lab, stock, board_audit
except ImportError:
    import lab, stock, board_audit

CASES={
 "reset-baseline":("S02","probe_m55_reset_contract.py","7a9ab7bbbdb08b37d0c40a08ba9cc4d65fd2fda7",[]),
 "reset-aware":("S02","probe_m55_reset_contract.py","7a9ab7bbbdb08b37d0c40a08ba9cc4d65fd2fda7",["--reset-aware"]),
 "gpu":("S03","verify_nema_functional_textures.py","6710838c51dcf3cd9b6a9570a6ff3c7c349b6ecc",[]),
 "uart":("S04","verify_uart1_adapter.py","a992bd04788f72eaa3f19d0892d7762b31165ae7",[]),
 "uart-rx":("S04","verify_uart1_adapter.py","a992bd04788f72eaa3f19d0892d7762b31165ae7",["--rx-fifo"]),
 "imu16":("S05","verify_imu_raw_fifo.py","1982e408aab3b0657bd18ea7816748c9fd97ceaa",["--frame-bytes","16"]),
 "imu32":("S05","verify_imu_raw_fifo.py","1982e408aab3b0657bd18ea7816748c9fd97ceaa",["--frame-bytes","32"]),
 "pmic-gpio":("S05","verify_pmic_gpio_storage.py","d9c9dc141f7963c64822431dedc5053d62d90868",[]),
 "uart2-rx":("S04","verify_uart2_receive.py","cf5ad761f47803144b624801e596011b7cef925d",[]),
 "uart-timeout":("S04","verify_uart_rx_timeout.py","5d992fb12bd964d0a7a0830bbeb74f3bf64681d2",[]),
 "pmic-interrupt":("S05","verify_pmic_interrupt_registers.py","8aa5be7eef1d94e99068a5e495829e81f43075ec",[]),
 "watchdog-pending":("S06","verify_renode_watchdog.py","feffa94d1254cfadb90db5ee474c3841929a44d0",["--case","pending-mask-restart","--case","software-pending"]),
 "watchdog-gate":("S02","verify_renode_watchdog.py","feffa94d1254cfadb90db5ee474c3841929a44d0",["--case","gate-disabled","--case","gate-brownout-only","--case","gate-watchdog","--case","gate-both"]),
 "imu-transport-le":("S05","verify_imu_fifo_transport.py","60f9e866138f4b3c5e93e76f72afcc888ffe8a4f",[]),
 "imu-transport-be":("S05","verify_imu_fifo_transport.py","60f9e866138f4b3c5e93e76f72afcc888ffe8a4f",["--big-endian"]),
 "uart-cpu1":("S04","verify_uart1_irq_cpu.py","4f12835a80a939101823022a3759fceee945669c",["--module","1"]),
 "uart-cpu2":("S04","verify_uart1_irq_cpu.py","4f12835a80a939101823022a3759fceee945669c",["--module","2"]),
 "uart-cpu3":("S04","verify_uart1_irq_cpu.py","4f12835a80a939101823022a3759fceee945669c",["--module","3"]),
 "uart-cpu-tx1":("S04","verify_uart1_irq_cpu.py","4f12835a80a939101823022a3759fceee945669c",["--module","1"]),
 "uart-cpu-tx2":("S04","verify_uart1_irq_cpu.py","4f12835a80a939101823022a3759fceee945669c",["--module","2"]),
 "uart-cpu-tx3":("S04","verify_uart1_irq_cpu.py","4f12835a80a939101823022a3759fceee945669c",["--module","3"]),
 "uart-enable":("S04","verify_uart_enable_irq.py","7f3f9f41a2aa886eb7fff27d4879fb8ca8e93d6e",[]),
 "pmic-adc-config":("S06","verify_pmic_adc_storage.py","cea471447fe70a6b05633677667e2088f8671b6a",[]),
 "recovery-mram":("S07","verify_recovery_mram_boundaries.py","b0f223e7873a7b06870a979471f74e24c37b08c1",[]),
 "imu-config-candidate":("S05","verify_imu_fifo_configuration.py","848a4fa6a8a2064be1cd0f5289b9a08efb916f8d",[]),
 "imu-config":("S05","verify_imu_fifo_configuration.py","848a4fa6a8a2064be1cd0f5289b9a08efb916f8d",[]),
 "imu-gpio":("S05","verify_imu_fifo_gpio.py","2cc8ca80808bd9bed299bd872be0a931d4945d17",[]),
 "pmic-buck":("S06","verify_pmic_buck_storage.py","c3eecb86f8e50ac14b752a6348e3188b7d2b4d63",[]),
 "imu-threshold":("S05","verify_imu_fifo_threshold.py","844acc5cdecd21bf73ece24dd789caa14d0a4917",[]),
 "watchdog-negative":("S06","verify_renode_watchdog.py","feffa94d1254cfadb90db5ee474c3841929a44d0",["--case","unsupported-xtal","--case","partial-access","--case","invalid-restart"]),
 "recovery-power":("S07","verify_recovery_power_cycle.py","4b3a48e0f958f142e5b84eb16503761c61fd6595",[]),
 "watchdog-extended":("S06","verify_renode_watchdog.py","feffa94d1254cfadb90db5ee474c3841929a44d0",["--case","counter-only","--case","lfrc-div1k","--case","lfrc-div16k","--case","counter-wrap"]),
 "watchdog":("S06","verify_renode_watchdog.py","feffa94d1254cfadb90db5ee474c3841929a44d0",["--case","interrupt-delivery","--case","clock-off","--case","lfrc-div8","--case","restart"])
}
SCOPES={
 "S02":"synthetic CPU reset and NVIC, including known baseline defect",
 "S03":"isolated GPU packing and texture functional policies; no physical panel or live guest",
 "S04":"isolated UART transport only; not BLE ATT, FPC electrical signaling or actual inter-temple runtime",
 "S05":"isolated synthetic IMU FIFO; not actual sensor data, bus integration or physical IRQ",
 "S06":"synthetic watchdog virtual timing and IRQ; no measured clock, battery or power consumption",
 "S07":"Isolated peripheral power-cycle policy, not firmware update, recovery or physical power loss"
}
# Pinned current model permits explicit interrupt-enabled RX FIFO on
# UART0 and UART2. The old UART0 test incorrectly rejects UART2.
# Keep original negative tests for UART1/3, add a positive UART2
# construction and reject both supported modules when interrupts are off.
RX_MODEL_BLOB="aa501736daf0c7cf3271ab632f49fba25a83fed0"
RX_GATE=b'if(receiveFifo && ((module!=0 && module!=2) || !interrupts))throw new System.ArgumentException("RX FIFO requires interrupt-enabled UART0 or UART2");'
RX_OLD="""for module in (1,2,3):
    try:BlackwallUartAdapter(m,True,module,receiveFifo=True)
    except Exception:check('invalid-module-'+str(module),True)
    else:raise Exception('RX profile accepted on wrong module')
"""
RX_NEW="""for module in (1,3):
    try:BlackwallUartAdapter(m,True,module,receiveFifo=True)
    except Exception:check('invalid-module-'+str(module),True)
    else:raise Exception('RX profile accepted on wrong module')
u2=BlackwallUartAdapter(m,True,2,receiveFifo=True)
check('explicit-uart2-supported',u2.ReceiveFifo and u2.RxPending==0)
for module in (0,2):
    try:BlackwallUartAdapter(m,False,module,receiveFifo=True)
    except Exception:check('interrupts-required-'+str(module),True)
    else:raise Exception('RX accepted without interrupts')
"""
def reconcile_rx(source,model):
    lab.require(board_audit.git_blob_sha(model)==RX_MODEL_BLOB and model.count(RX_GATE)==1,"exact RX capability source")
    lab.require(source.count(RX_OLD)==1 and RX_NEW not in source,"exact outdated test anchor")
    changed=source.replace(RX_OLD,RX_NEW,1)
    lab.require(changed.replace(RX_NEW,RX_OLD,1)==source,"unrelated test changes")
    return changed
def adapt(source,case,clang,lld,image):
    changes=[]
    if case.startswith("reset-") or case.startswith("watchdog") or case.startswith("uart-cpu"):
        changes.extend((("/opt/homebrew/opt/llvm@21/bin/clang",str(clang)),
                        ("/opt/homebrew/opt/lld@21/bin/ld.lld",str(lld))))
    if case in ("uart","uart-rx") or case.startswith("uart-cpu"):
        changes.append(("blackwall-renode:1.17.0-local",image))
    if case=="gpu":
        changes.append(("'--cpus','1','--mount'","'--cpus','1','--pids-limit','128','--cap-drop','ALL','--security-opt','no-new-privileges','--mount'"))
    for old,new in changes:
        lab.require(source.count(old)==1,"public runner adaptation anchor")
        source=source.replace(old,new,1)
    return source
# The public threshold suite historically composed a private earlier model.
# The exact frozen stock source already contains the three constituent
# classes. Rebase only the input-selection code, not the test body.
THRESHOLD_OLD="""model=(S/'mspi0-rx-main-01/stock24/strict.cs').read_text()
for name in ['renode-imu-raw-fifo.cs','renode-imu-fifo-threshold.cs','renode-imu-fifo-transport.cs']:
 p=ROOT/'tools'/name
 if p.exists():model+='\\n'+p.read_text()
"""
THRESHOLD_NEW="""model=(ROOT/'models/stock24/strict.cs').read_text()
"""
def threshold_runner(source,model):
    try:from . import nor_window_probe as nw
    except ImportError:import nor_window_probe as nw
    lab.require(board_audit.git_blob_sha(model)=="2c1483e9c153d6266a4308ac1a8fe271c9210221","frozen stock model identity")
    lab.require(all(model.count(("class "+name+" ").encode())==1 or model.count(("class "+name+" :").encode())==1 for name in ("BlackwallImuRawFifo","BlackwallImuFifoThreshold","BlackwallImuFifoTransport")),"threshold class inventory")
    lab.require(source.count(THRESHOLD_OLD)==1,"threshold input anchor")
    changed=source.replace(THRESHOLD_OLD,THRESHOLD_NEW,1)
    lab.require(changed.replace(THRESHOLD_NEW,THRESHOLD_OLD,1)==source,"threshold test changed")
    return changed
TRANSPORT_OLD="""    source=(args.simulator/'mspi0-rx-main-01/stock24/strict.cs').read_text()
    for name in ['renode-imu-identity.cs','renode-imu-raw-fifo.cs','renode-imu-fifo-threshold.cs','renode-imu-fifo-transport.cs']:source+='\\n'+(ROOT/'tools'/name).read_text()
"""
TRANSPORT_NEW="""    source=(ROOT/'models/stock24/strict.cs').read_text()
"""
CPU_OLD="""    names=['renode-strict-mmio.cs','renode-memory-policy.cs','renode-system-control.cs','renode-reset-controller.cs','renode-watchdog.cs']
    (out/'strict.cs').write_text('\\n'.join((ROOT/'tools'/n).read_text() for n in names))
"""
CPU_NEW="""    (out/'strict.cs').write_bytes((ROOT/'models/stock24/strict.cs').read_bytes())
"""
def replace_exact(source,old,new):
    lab.require(source.count(old)==1 and new not in source,"exact public input anchor")
    changed=source.replace(old,new,1)
    lab.require(changed.replace(new,old,1)==source,"unrelated runner changes")
    return changed
UART_WALL="e=EmulationManager.Instance.CurrentEmulation;e.StartAll();time.sleep(1);e.PauseAll()"
UART_VIRTUAL="""from Antmicro.Renode.Time import TimeInterval
cpu=m['sysbus.cpu'];bus=m.SystemBus
def irq_snapshot():
    module=int(u.Module)
    bit=1<<(15+module)
    return dict(module=module,pc=int(cpu.PC.RawValue),reads=int(u.Reads),writes=int(u.Writes),power_blocks=int(u.PowerBlocks),control=int(u.Control),mask=int(u.InterruptMask),raw=int(u.RawInterrupts),masked=int(u.MaskedInterrupts),mask_writes=int(u.InterruptMaskWrites),transitions=int(u.IRQTransitions),irq=bool(u.IRQ.IsSet),nvic_enabled=bool(int(bus.ReadDoubleWord(0xe000e100))&bit),nvic_pending=bool(int(bus.ReadDoubleWord(0xe000e200))&bit),nvic_active=bool(int(bus.ReadDoubleWord(0xe000e300))&bit))
before=int(cpu.ExecutedInstructions)
Console.WriteLine('G2_UART_STATE '+json.dumps(dict(phase='before',state=irq_snapshot())))
EmulationManager.Instance.CurrentEmulation.RunFor(TimeInterval.FromMicroseconds(10000))
Console.WriteLine('G2_UART_STATE '+json.dumps(dict(phase='after',state=irq_snapshot())))
Console.WriteLine('G2_UART_EXEC '+json.dumps(dict(before=before,after=int(cpu.ExecutedInstructions),pc=int(cpu.PC.RawValue),cfsr=int(bus.ReadDoubleWord(0xe000ed28)),hfsr=int(bus.ReadDoubleWord(0xe000ed2c)),guards=int(g.AccessCount),paused=bool(m.IsPaused))))
Console.Out.Flush()"""
# Frozen stock UART1/2/3 explicitly disable the enable-time TX quirk.
# The historical guest waits for that suppressed event before transmitting.
# Separate TX-only diagnostic: two actual bytes, two completion IRQs.
# Keep the old failing cases and never enable the quirk in the board.
UART_TX_OLD="""    R(0x4003a038)=0x20;
    __asm__ volatile("cpsie i":::"memory");
    while(result[0]!=1) {}
    R(0x4003a038)=1; R(0x4003a000)='Z';"""
UART_TX_NEW="""    R(0x4003a038)=1;
    __asm__ volatile("cpsie i":::"memory");
    R(0x4003a000)='Y';
    while(result[0]!=1) {}
    R(0x4003a000)='Z';"""
def uart_tx_runner(source,board,module):
    import re
    lab.require(board_audit.git_blob_sha(board)=="394476165341baccf02f896eaee9720ba4af722f","exact stock board")
    block=re.search(r"(?m)^uart"+str(module)+r"_adapter: [^\n]+\n(?:[ \t]+[^\n]*\n)*",board.decode())
    lab.require(block is not None and "txInterruptQuirks: false" in block.group(),"frozen no-quirk UART profile")
    source=replace_exact(source,UART_TX_OLD,UART_TX_NEW)
    return replace_exact(source,"words=[2,0x21,0x1234,31+module],tx=[90]","words=[2,1,0x1234,31+module],tx=[89,90]")
def uart_execution(log):
    rows=[json.loads(s.split("G2_UART_EXEC ",1)[1]) for s in log.splitlines() if s.startswith("G2_UART_EXEC ")]
    lab.require(len(rows)==1,"native UART execution witness")
    x=rows[0]
    lab.require(set(x)=={"before","after","pc","cfsr","hfsr","guards","paused"} and all(type(x[k]) is int for k in ("before","after","pc","cfsr","hfsr","guards")) and x["before"]==0 and x["after"]>0 and x["cfsr"]==x["hfsr"]==x["guards"]==0 and x["paused"] is True,"native UART CPU progress/fault evidence")
    return x
def imu_identity_candidate(model,replacement):
    # A separate diagnostic candidate: the public runner requires
    # initialIregReady, absent from the frozen stock identity constructor.
    # Replace the complete identity namespace only, never the production board.
    lab.require(board_audit.git_blob_sha(model)=="2c1483e9c153d6266a4308ac1a8fe271c9210221" and board_audit.git_blob_sha(replacement)=="eb1114a0d576bdf5e0e3f35e927c95cf13a0a3f3","exact candidate inputs")
    marker=b"namespace Antmicro.Renode.Peripherals.Miscellaneous"
    anchor=model.index(b"public interface IBlackwallImuIndirectExtension")
    start=model.rfind(marker,0,anchor);end=model.index(b"\n"+marker,anchor)
    old=model[start:end]
    lab.require(start>=0 and b"class BlackwallImuGafBootstrap" in old and b"initialIregReady" not in old and b"initialIregReady" in replacement,"identity version boundary")
    lab.require(b"BlackwallImuGafBootstrap" not in model[:start]+model[end:],"external bootstrap dependency")
    return model[:start]+replacement+b"\n"+model[end:]
def gpio_runner(source,model,core,int1):
    lab.require(board_audit.git_blob_sha(model)=="2c1483e9c153d6266a4308ac1a8fe271c9210221" and board_audit.git_blob_sha(core)=="aa501736daf0c7cf3271ab632f49fba25a83fed0" and board_audit.git_blob_sha(int1)=="973d2c45b60179b603dc28f130e99deceb0f7790","exact GPIO inputs")
    def gpio(raw):
        i=raw.index(b"    public sealed class BlackwallGpioInterruptIdle")
        return raw[i:raw.index(b"    public sealed class BlackwallGpioConfig",i)]
    lab.require(gpio(model)==gpio(core) and b"BlackwallGpioInterruptIdle gpioInterruptController = null)" in model and b"GpioInterrupts = gpioInterruptIdle ? (gpioInterruptController ?? new BlackwallGpioInterruptIdle()) : null;" in model and b"class BlackwallImuInt1Gpio" not in model,"frozen GPIO composition boundary")
    for name in (b"BlackwallImuRawFifo",b"BlackwallImuFifoThreshold",b"BlackwallImuFifoTransport"):
        lab.require(model.count(b"class "+name+b" ")==1,"FIFO class identity")
    start=source.index("model=(S/'mspi0-rx-main-01/stock24/strict.cs')")
    end=source.index("model+='''",start)
    return replace_exact(source,source[start:end],"model=(ROOT/'models/stock24/strict.cs').read_text()+'\\n'+(ROOT/'tools/renode-imu-int1-gpio.cs').read_text()\n")
def frozen_runner(source,model,case):
    lab.require(board_audit.git_blob_sha(model)=="2c1483e9c153d6266a4308ac1a8fe271c9210221","frozen public stock identity")
    if case in ("imu-config","imu-config-candidate"):
        for name in ("BlackwallImuIdentity","BlackwallImuRawFifo","BlackwallImuFifoThreshold","BlackwallImuFifoTransport","BlackwallImuFifoConfiguration"):
            lab.require(model.count(("class "+name+" ").encode())==1,"configuration class inventory")
        old="""model=(S/'mspi0-rx-main-01/stock24/strict.cs').read_text()
for n in ['renode-imu-identity.cs','renode-imu-raw-fifo.cs','renode-imu-fifo-threshold.cs','renode-imu-fifo-transport.cs','renode-imu-fifo-configuration.cs']:
 p=ROOT/'tools'/n
 if p.exists():model+='\\n'+p.read_text()
"""
        return replace_exact(source,old,"model=(ROOT/'models/stock24/strict.cs').read_text()\n")
    if case.startswith("imu-transport"):
        for name in ("BlackwallImuIdentity","BlackwallImuRawFifo","BlackwallImuFifoThreshold","BlackwallImuFifoTransport"):
            lab.require(model.count(("class "+name+" ").encode())==1,"transport class inventory")
        return replace_exact(source,TRANSPORT_OLD,TRANSPORT_NEW)
    if case.startswith("uart-cpu"):
        for token in (b"AttachIrqProbe",b"IrqHandlerEntries",b"IrqExceptionEntries",b"LastActiveVector"):
            lab.require(token in model,"UART native IRQ capability")
        return replace_exact(replace_exact(source,CPU_OLD,CPU_NEW),UART_WALL,UART_VIRTUAL)
    raise ValueError("unknown frozen input case")
def validate(case,r):
    lab.require(r.get("passed") is True,"component suite did not pass")
    if case=="recovery-mram":
        lab.require(r.get("hardware_accessed") is False and r.get("silicon_rom_permissions_verified") is False and r.get("scope")=="C# policy23 + full-scope11 + boot-scope18 + actual Program rejection8 with full4MiB before/after; CPU registers are synthetic and guest does not execute.","recovery scope")
        return dict(checks=60,atomic_rejections=8)
    if case=="uart-enable":
        lab.require(r.get("hardware_accessed") is False and r.get("Apollo_TX_event_timing_verified") is False,"UART timing scope")
    if case=="recovery-power":
        lab.require(r.get("marker")==["BLACKWALL_RECOVERY_POWER 24"],"power lifecycle exact assertion count")
        return dict(checks=24)
    if case.startswith("uart-cpu"):
        module=int(case[-1])
        tx_only=case.startswith("uart-cpu-tx")
        expected=dict(words=[2,1 if tx_only else 0x21,0x1234,31+module],tx=[89,90] if tx_only else [90],entries=2,exceptions=2,active=31+module,irq=False,assertions=2)
        lab.require(r.get("expected")==expected and r.get("observed")==expected,"native guest IRQ evidence")
        return dict(module=module,guest_irq_entries=2,exception_entries=2,active_vector=31+module,tx_bytes=len(expected["tx"]))
    if case in ("imu-config","imu-config-candidate"):
        count=r.get("count")
        lab.require(type(count) is int and count>0 and len(r.get("checks",[]))==count and r.get("original_arm_executed") is False and {"configured-ready","configured-fifo-bytes","reset-clears-config-and-gates","shared-smc-reserved-change-rejected"}<=set(r["checks"]),"IMU configuration evidence")
        return dict(checks=count)
    if case=="imu-gpio":
        count=r.get("count")
        lab.require(type(count) is int and count>0 and len(r.get("checks",[]))==count and r.get("original_arm_executed") is False and {"initial-low","pulse-before-expiry","pulse-expiry-status-still-high","pulse-reset-cancels-timer","active-low-profile-rejected"}<=set(r["checks"]),"GPIO transport evidence")
        return dict(checks=count)
    if case.startswith("imu-transport"):
        count=r.get("count")
        lab.require(type(count) is int and count>0 and len(r.get("checks",[]))==count and r.get("real_iom_backend") is True and r.get("original_firmware_executed") is False and r.get("big_endian") is (case=="imu-transport-be"),"IOM transport evidence")
        return dict(checks=count,big_endian=r["big_endian"])
    if case=="imu-threshold":
        count=r.get("count")
        lab.require(type(count) is int and count>0 and len(r.get("checks",[]))==count and r.get("physical_gpio_connected") is False and r.get("original_arm_executed") is False,"threshold scope")
        lab.require({"stale-clear-preserves-new-event","pre-reset-clear-cannot-clear-new-event","valid-status-after-rejections"}<=set(r["checks"]),"threshold negative evidence")
        return dict(checks=count)
    if case.startswith("reset-"):
        aware=case=="reset-aware"
        checks=r.get("checks")
        lab.require(isinstance(checks,dict) and len(checks)>0 and all(v is True for v in checks.values()),"reset audit checks")
        lab.require(len(r.get("cases",[]))==7 and r.get("reset_aware_model") is aware and
                    r.get("baseline_engine_defect_reproduced") is (not aware) and
                    r.get("declared_synthetic_reset_contract_verified") is aware and
                    r.get("hardware_accessed") is False,"reset audit scope")
        return dict(checks=len(checks),cases=7,baseline_defect_reproduced=not aware,reset_aware=aware)
    if case=="gpu":
        checks=r.get("checks")
        lab.require(isinstance(checks,dict) and set(checks)=={"packing","texture"} and
                    all(type(v) is int and v>0 for v in checks.values()) and r.get("hardware_validated") is False,"GPU scope")
        return dict(checks=checks)
    if case.startswith("watchdog"):
        cases=r.get("cases")
        expected=set(CASES[case][3][1::2])
        lab.require(isinstance(cases,dict) and set(cases)==expected and
                    all(v.get("passed") is True and all(v["observed"].get(k)==x for k,x in v["expected"].items()) for v in cases.values()) and r.get("hardware_validated") is False,"watchdog scope")
        return dict(cases=len(cases))
    count=r.get("assertion_count" if case in ("uart","uart-rx") else "count")
    lab.require(type(count) is int and count>0 and isinstance(r.get("checks"),list) and len(r["checks"])==count,"component assertion count")
    if case.startswith("imu"):
        lab.require(r.get("original_firmware_executed") is False and r.get("bus_integration") is False,"IMU scope")
        if case=="imu32":lab.require(r.get("frame_bytes")==32,"IMU frame extent")
    if case=="uart-enable":
        lab.require(all("no-new-TX-cause-on-enable-"+str(n) in r["checks"] and "actual-byte-still-raises-TX-"+str(n) in r["checks"] for n in range(4)),"UART profile controls")
    if case=="uart-rx":
        lab.require({"invalid-module-1","invalid-module-3","explicit-uart2-supported","interrupts-required-0","interrupts-required-2"}<=set(r["checks"]),"RX capability boundary tests missing")
    return dict(checks=count)
def run(repo,case,clang,lld):
    repo=lab.check_upstream(repo);lab.inspect_image()
    stage,script,blob,args=CASES[case]
    source=(repo/"tools"/script).read_bytes()
    lab.require(board_audit.git_blob_sha(source)==blob,"exact public runner identity")
    with tempfile.TemporaryDirectory(prefix="g2-parallel-stage-") as folder:
        root=Path(folder);root.chmod(0o700)
        # Copy only public pinned tool and test sources; never modify checkout.
        local=root/"public-source";local.mkdir()
        for name in ("tools","tests"):
            shutil.copytree(repo/name,local/name,ignore=shutil.ignore_patterns("__pycache__"))
        image=lab.PINS["renode"]["image"]
        path=local/"tools"/script
        runner=source.decode()
        if case=="uart-rx":
            runner=reconcile_rx(runner,(repo/"tools/renode-strict-mmio.cs").read_bytes())
        if case=="imu-gpio":
            model=(repo/"models/stock24/strict.cs").read_bytes()
            runner=gpio_runner(runner,model,(repo/"tools/renode-strict-mmio.cs").read_bytes(),(repo/"tools/renode-imu-int1-gpio.cs").read_bytes())
            target=local/"models/stock24";target.mkdir(parents=True)
            (target/"strict.cs").write_bytes(model)
        if case=="imu-threshold":
            model=(repo/"models/stock24/strict.cs").read_bytes()
            runner=threshold_runner(runner,model)
            target=local/"models/stock24";target.mkdir(parents=True)
            (target/"strict.cs").write_bytes(model)
        if case.startswith(("imu-transport","uart-cpu")) or case in ("imu-config","imu-config-candidate"):
            model=(repo/"models/stock24/strict.cs").read_bytes()
            runner=frozen_runner(runner,model,case)
            target=local/"models/stock24";target.mkdir(parents=True)
            if case=="imu-config-candidate":
                model=imu_identity_candidate(model,(repo/"tools/renode-imu-identity.cs").read_bytes())
            (target/"strict.cs").write_bytes(model)
            if case.startswith("uart-cpu"):
                board=(repo/"models/stock24/board.repl").read_bytes()
                lab.require(board_audit.git_blob_sha(board)=="394476165341baccf02f896eaee9720ba4af722f","exact stock board")
                (target/"board.repl").write_bytes(board)
                if case.startswith("uart-cpu-tx"):runner=uart_tx_runner(runner,board,int(case[-1]))
        path.write_text(adapt(runner,case,clang,lld,image))
        home=root/"home";home.mkdir()
        base=home/"Library/Application Support/Blackwall/simulator";base.mkdir(parents=True)
        output=base/"case"
        extra=list(args)
        if case.startswith("watchdog"):extra+=["--image",image]
        env=dict(os.environ,HOME=str(home),PYTHONDONTWRITEBYTECODE="1")
        input_args=[str(base),str(output)] if case in ("imu-threshold","imu-config","imu-config-candidate","imu-gpio") or case.startswith("imu-transport") else [str(output)]
        if case.startswith("uart-cpu"):input_args=[str(local/"models/stock24/board.repl"),str(output)]
        process=subprocess.run([sys.executable,str(path),*input_args,*extra],cwd=local,env=env,capture_output=True,timeout=900)
        # These selected suites use only synthetic public inputs.
        print(process.stdout.decode(errors="replace")[-12000:])
        if process.returncode:
            print(process.stderr.decode(errors="replace")[-6000:])
            # Only public synthetic component logs, bounded in CI.
            for logfile in sorted(output.rglob("*.log"))[:12]:
                if logfile.is_file() and not logfile.is_symlink():
                    with logfile.open("rb") as f:
                        f.seek(max(0,logfile.stat().st_size-8192))
                        print("COMPONENT_DIAGNOSTIC "+str(logfile.relative_to(output)))
                        print(f.read(8192).decode(errors="replace"))
        lab.require(process.returncode==0,"public component runner failed")
        report=output/"audit/report.json" if case.startswith("reset-") else output/"report.json"
        lab.require(report.is_file() and report.stat().st_size<=4*1024*1024,"missing component report")
        result=validate(case,json.loads(report.read_text()))
        if case.startswith("uart-cpu"):result["execution"]=uart_execution((output/"renode.log").read_text())
        stock.emit(stage="parallel-component",lane=stage,case=case,status="passed",source_blob=blob,**result,scope={"uart-cpu1":"Synthetic Cortex-M55 guest UART1 IRQ16; not physical transport","uart-cpu2":"Synthetic Cortex-M55 guest UART2 IRQ17; not physical transport","uart-cpu3":"Synthetic Cortex-M55 guest UART3 IRQ18; not physical transport","imu-transport-le":"Synthetic little-endian IMU FIFO through IOM4 backend","imu-transport-be":"Synthetic big-endian IMU FIFO through IOM4 backend","imu-threshold":"Frozen public stock component, synthetic IOM status transfer and stale threshold acknowledgments, no physical GPIO","pmic-gpio":"Isolated PMIC guest-written GPIO configuration, no pin voltage or IRQ wiring","pmic-interrupt":"Isolated PMIC idle event/enable W1S/W1C banks, no physical IRQ wiring","uart2-rx":"Isolated UART2 clean-byte FIFO; not physical FPC or timing","uart-timeout":"Opt-in UART0 nominal virtual timeout; no physical baud or timing","watchdog-gate":"Synthetic watchdog request gating, not physical reset delivery"}.get(case,SCOPES[stage]),stage_accepted=False,physical_device_verified=False)
    return 0
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blackwall",type=Path,required=True);p.add_argument("--case",choices=CASES,required=True);p.add_argument("--clang",type=Path,required=True);p.add_argument("--lld",type=Path,required=True);a=p.parse_args()
    try:sys.exit(run(a.blackwall,a.case,a.clang,a.lld))
    except Exception as exc:
        stock.emit(stage="parallel-component",lane=CASES[a.case][0],case=a.case,status="failed",error_type=type(exc).__name__,reason=str(exc),stage_accepted=False,physical_device_verified=False);sys.exit(1)
