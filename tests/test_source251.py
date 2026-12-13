import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from source251 import decode, linear
from slice251 import Slice
from reconstruct251 import flow, walk
from check251 import verify


class SourceTests(unittest.TestCase):
    def test_displacement(self):
        for raw, asm in [('59530002','MOV @WR6+0x2,WR10'),
                         ('19c70001','MOV @WR14+0x1,R12'),
                         ('693fffff','MOV WR6,@SPX-0x1'),
                         ('29108000','MOV R1,@DR0-0x8000')]:
            self.assertEqual(decode(bytes.fromhex(raw),0).asm(),asm)

    def test_reject(self):
        for raw in ('9a80','7e','7f80','a500','7e0b01'):
            with self.assertRaises(ValueError):
                decode(bytes.fromhex(raw),0)

    def test_alias(self):
        vm = Slice({}, {})
        vm.put('DR8',0xdeadbeef)
        self.assertEqual(vm.get('WR10'),0xbeef)
        vm.put('R11',0x11)
        self.assertEqual(vm.get('DR8'),0xdeadbe11)

    def test_branch(self):
        rows = linear(bytes.fromhex('740178fcaa'),0,5)
        edges, unknown, _ = flow(rows,{0})
        self.assertEqual(walk(edges,{0}),{0,2,4})
        self.assertIn(('branch',0),edges[2])
        self.assertFalse(unknown)

    def test_indirect(self):
        rows = linear(bytes.fromhex('9918aa'),0,3)
        self.assertEqual(Slice(rows,{}).run(0),0)
        self.assertEqual(flow(rows,{0})[1],[0])

    def test_unknown_memory(self):
        with self.assertRaises(KeyError):
            Slice({},{}).load(512,1)

    def test_limit(self):
        with self.assertRaises(TimeoutError):
            Slice(linear(bytes.fromhex('80fe'),0,2),{}).run(0,limit=4)

    @unittest.skipUnless(os.getenv('HH_PRIVATE'),'private S29')
    def test_private(self):
        image = (Path(os.environ['HH_PRIVATE'])/'boot').read_bytes()
        rows = linear(image,64,0x1aa4)
        self.assertEqual(len(rows),2587)
        result = verify(rows,image)
        self.assertEqual(result['total'],1917)
        self.assertEqual(len(result['executed']),313)
        self.assertEqual(len(result['classifier']),19)
