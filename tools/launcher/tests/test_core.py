# SPDX-License-Identifier: BSD-2-Clause-Patent
import sys, tempfile, unittest, hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import *

class PreflightTests(unittest.TestCase):
    def test_empty(self): self.assertEqual(device_checks(lambda _:Result(True,'List of devices attached'))[0].status,'blocked')
    def test_multiple(self): self.assertEqual(device_checks(lambda _:Result(True,'a device\nb device'))[0].status,'blocked')
    def test_unauthorized(self): self.assertEqual(device_checks(lambda _:Result(True,'a unauthorized'))[0].status,'blocked')
    def test_network(self): self.assertEqual(device_checks(lambda _:Result(True,'192.168.1.1:5555 device'))[0].status,'blocked')
    def test_unknown_transport(self): self.assertEqual(device_checks(lambda _:Result(True,'a device transport_id:1'))[0].status,'blocked')
    def test_wrong_model(self):
        def runner(args):return Result(True,'a device usb:1-1' if args[1]=='devices' else 'TB324ZC')
        self.assertEqual(device_checks(runner)[0].status,'blocked')
    def test_valid_model_never_grants_write(self):
        def runner(args):return Result(True,'secret-serial device usb:1-1' if args[1]=='devices' else 'Lenovo TB323FU')
        checks=device_checks(runner);data=report('install',checks)
        self.assertEqual(checks[0].status,'pass');self.assertFalse(data['execution_enabled']);self.assertNotIn('secret-serial',str(data));self.assertEqual(checks[-1].status,'review')
    def test_model_boundary(self):
        self.assertTrue(model_matches('Lenovo TB323FU')); self.assertFalse(model_matches('TB323FU2'));self.assertFalse(model_matches('baldur'))
    def test_wrong_command_rejected(self):
        with self.assertRaises(ValueError):run_readonly(['fastboot','flash','boot','x.img'])
    def test_tampered_contract(self):
        with tempfile.TemporaryDirectory() as p:self.assertEqual(contract_check(Path(p)).status,'blocked')
    def test_upstream_contract(self):self.assertEqual(contract_check(Path(__file__).resolve().parents[3]).status,'pass')
    def test_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fixture.img';p.write_bytes(b'fixture')
            self.assertEqual(image_check(p,hashlib.sha256(b'fixture').hexdigest()).status,'pass')
            self.assertEqual(image_check(p,'0'*64).status,'blocked')
            self.assertEqual(image_check(p,'').status,'review')
    def test_plans_never_enable_execution(self):
        for mode in STEPS:
            self.assertFalse(report(mode,[])['execution_enabled'])
        with self.assertRaises(ValueError):report('flash',[])

if __name__=='__main__':unittest.main()
