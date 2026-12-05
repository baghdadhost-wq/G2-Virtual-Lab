import unittest
from emulation import gpu_ring_lifecycle as g
class GpuLifecycleTests(unittest.TestCase):
    def test_marker(self):
        self.assertEqual(g.assess(b"G2_RING_LIFECYCLE 14")["checks"],14)
        for out in (b"G2_RING_LIFECYCLE 13",b"G2_RING_LIFECYCLE 14\nG2_RING_LIFECYCLE 14",b"G2_RING_LIFECYCLE 14\nThere was an error executing"):
            with self.assertRaises(ValueError):g.assess(out)
