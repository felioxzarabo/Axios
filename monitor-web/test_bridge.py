import unittest,struct
from unittest.mock import patch,MagicMock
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
 def test_rejects_other_channels_aux_and_invalid_levels(self):
  for body in ({'channel':1,'aux':4,'db':-10},{'channel':0,'aux':3,'db':-10},{'channel':0,'aux':4,'db':float('nan')},{'channel':0,'aux':4,'db':1},{'channel':False,'aux':4,'db':-10},{'channel':0,'aux':4,'db':-10,'reg':80}):
   with self.assertRaises(ValueError):bridge.validate_write(body)
  self.assertEqual(bridge.validate_write({'channel':0,'aux':4,'db':-60}),-60)
 def test_write_preserves_flags_and_checks_readback(self):
  sock=MagicMock()
  with patch.object(bridge.socket,'socket') as factory, patch.object(bridge,'query',side_effect=[True,0x8000,0x8258]):
   factory.return_value.__enter__.return_value=sock
   self.assertEqual(bridge.write_ch1(-60),-60)
   packet=sock.sendto.call_args.args[0]
   self.assertEqual(packet[2],3)
   self.assertEqual(struct.unpack('>HH',packet[3:-2]),(0x50,0x8258))
  with patch.object(bridge.socket,'socket'),patch.object(bridge,'query',side_effect=[True,0,123]):
   with self.assertRaises(TimeoutError):bridge.write_ch1(-60)
if __name__=='__main__':unittest.main()
