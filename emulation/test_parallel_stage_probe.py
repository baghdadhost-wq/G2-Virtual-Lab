import unittest
from emulation import parallel_stage_probe as p
class ParallelStageTests(unittest.TestCase):
    def test_all_lanes(self):
        self.assertEqual({x[0] for x in p.CASES.values()},{"S02","S03","S04","S05","S06","S07"})
    def test_no_silent_success(self):
        for case in p.CASES:
            with self.assertRaises(ValueError):p.validate(case,{"passed":False})
    def test_gpu(self):
        good=dict(passed=True,checks=dict(packing=1,texture=1),hardware_validated=False)
        self.assertEqual(p.validate("gpu",good)["checks"]["packing"],1)
        good["hardware_validated"]=True
        with self.assertRaises(ValueError):p.validate("gpu",good)
    def test_adaptation(self):
        old="/opt/homebrew/opt/llvm@21/bin/clang /opt/homebrew/opt/lld@21/bin/ld.lld"
        self.assertEqual(p.adapt(old,"reset-aware","clang","lld","image"),"clang lld")
        with self.assertRaises(ValueError):p.adapt("unknown","reset-aware","clang","lld","image")

    def test_new_cases(self):
        for case in ("pmic-gpio","uart2-rx"):
            self.assertEqual(p.validate(case,dict(passed=True,count=2,checks=["a","b"]))["checks"],2)
            with self.assertRaises(ValueError):p.validate(case,dict(passed=True,count=2,checks=["a"]))
        expected={name:dict(passed=True,expected={"count":1},observed={"count":1}) for name in ("counter-only","lfrc-div1k","lfrc-div16k","counter-wrap")}
        self.assertEqual(p.validate("watchdog-extended",dict(passed=True,cases=expected,hardware_validated=False))["cases"],4)
        expected["counter-wrap"]["observed"]["count"]=0
        with self.assertRaises(ValueError):p.validate("watchdog-extended",dict(passed=True,cases=expected,hardware_validated=False))

    def test_rx_capability_evidence(self):
        good=dict(passed=True,assertion_count=5,checks=["invalid-module-1","invalid-module-3","explicit-uart2-supported","interrupts-required-0","interrupts-required-2"])
        self.assertEqual(p.validate("uart-rx",good)["checks"],5)
        good["checks"][2]="missing-uart2"
        with self.assertRaises(ValueError):p.validate("uart-rx",good)
        with self.assertRaises(ValueError):p.reconcile_rx(p.RX_OLD,b"not pinned")
    def test_watchdog_gate(self):
        names=p.CASES["watchdog-gate"][3][1::2]
        cases={n:dict(passed=True,observed={"allowed":False},expected={"allowed":False}) for n in names}
        self.assertEqual(p.validate("watchdog-gate",dict(passed=True,cases=cases,hardware_validated=False))["cases"],4)
        cases.pop(names[0])
        with self.assertRaises(ValueError):p.validate("watchdog-gate",dict(passed=True,cases=cases,hardware_validated=False))

    def test_power_lifecycle(self):
        self.assertEqual(p.validate("recovery-power",dict(passed=True,marker=["BLACKWALL_RECOVERY_POWER 24"]))["checks"],24)
        with self.assertRaises(ValueError):p.validate("recovery-power",dict(passed=True,marker=["BLACKWALL_RECOVERY_POWER 23"]))
    def test_threshold_negative_gate(self):
        checks=["stale-clear-preserves-new-event","pre-reset-clear-cannot-clear-new-event","valid-status-after-rejections"]
        row=dict(passed=True,count=3,checks=checks,physical_gpio_connected=False,original_arm_executed=False)
        self.assertEqual(p.validate("imu-threshold",row)["checks"],3)
        row["checks"][0]="wrong"
        with self.assertRaises(ValueError):p.validate("imu-threshold",row)

    def test_native_uart_guest(self):
        expected=dict(words=[2,0x21,0x1234,33],tx=[90],entries=2,exceptions=2,active=33,irq=False,assertions=2)
        self.assertEqual(p.validate("uart-cpu2",dict(passed=True,expected=expected,observed=expected))["guest_irq_entries"],2)
        with self.assertRaises(ValueError):p.validate("uart-cpu3",dict(passed=True,expected=expected,observed=expected))
    def test_transport_endian(self):
        row=dict(passed=True,count=2,checks=["one","two"],real_iom_backend=True,original_firmware_executed=False,big_endian=True)
        self.assertTrue(p.validate("imu-transport-be",row)["big_endian"])
        with self.assertRaises(ValueError):p.validate("imu-transport-le",row)

    def test_uart_execution_witness(self):
        import json
        row=dict(before=0,after=12,pc=0x438100,cfsr=0,hfsr=0,guards=0,paused=True)
        self.assertEqual(p.uart_execution("G2_UART_EXEC "+json.dumps(row))["after"],12)
        for change in (dict(after=0),dict(cfsr=1),dict(guards=1),dict(paused=False)):
            with self.assertRaises(ValueError):p.uart_execution("G2_UART_EXEC "+json.dumps(dict(row,**change)))
        with self.assertRaises(ValueError):p.uart_execution("")

    def test_tx_only_native_uart(self):
        for module in (1,2,3):
            expected=dict(words=[2,1,0x1234,31+module],tx=[89,90],entries=2,exceptions=2,active=31+module,irq=False,assertions=2)
            self.assertEqual(p.validate("uart-cpu-tx"+str(module),dict(passed=True,expected=expected,observed=expected))["tx_bytes"],2)
            with self.assertRaises(ValueError):p.validate("uart-cpu"+str(module),dict(passed=True,expected=expected,observed=expected))
            with self.assertRaises(ValueError):p.uart_tx_runner(p.UART_TX_OLD,b"not pinned",module)
