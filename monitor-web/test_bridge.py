import unittest,struct
import bridge
class ProtocolTests(unittest.TestCase):
 def test_only_aux4_read_registers_are_requested(self):
  frame=bridge.read_frame()
  self.assertEqual(frame[2],6)
  self.assertEqual(list(struct.unpack('>26H',frame[3:-2])),[0x50+i*0x3e for i in range(26)])
 def test_bad_crc_and_unrelated_registers_are_rejected(self):
  body=bytes([128,11,6])+struct.pack('>HHHH',0x50,600,0x4d,1200)
  packet=body+struct.pack('>H',bridge.crc(body))
  self.assertEqual(bridge.parse(packet),{0x50:600})
  self.assertEqual(bridge.parse(packet[:-1]+bytes([packet[-1]^1])),{})
  self.assertEqual(bridge.parse(packet+b'\x00'),{})
if __name__=='__main__':unittest.main()
