import http.client
import json
import struct
import threading
import time
import unittest
from unittest.mock import patch, MagicMock
import bridge

class ProtocolTests(unittest.TestCase):
    def test_only_aux4_registers_are_requested(self):
        frame = bridge.read_frame()
        self.assertEqual(frame[2], 6)
        self.assertEqual(list(struct.unpack('>26H', frame[3:-2])), [0x50+i*0x3e for i in range(26)])

    def test_bad_crc_and_unrelated_registers_are_rejected(self):
        body = bytes([128,11,6])+struct.pack('>HHHH',0x50,600,0x4d,1200)
        packet = body+struct.pack('>H',bridge.crc(body))
        self.assertEqual(bridge.parse(packet), {0x50:600})
        self.assertEqual(bridge.parse(packet[:-1]+bytes([packet[-1]^1])), {})
        self.assertEqual(bridge.parse(packet+b'\x00'), {})

    def test_rejects_other_aux_and_invalid_levels(self):
        for body in ({'channel':26,'aux':4,'db':-10},{'channel':0,'aux':3,'db':-10},{'channel':0,'aux':4,'db':float('nan')},{'channel':0,'aux':4,'db':1},{'channel':False,'aux':4,'db':-10},{'channel':0,'aux':4,'db':-10,'reg':80}):
            with self.assertRaises(ValueError): bridge.validate_write(body)
        for channel in range(26):
            self.assertEqual(bridge.validate_write({'channel':channel,'aux':4,'db':-60}), (channel,-60))

    def test_each_channel_write_preserves_flags_and_uses_only_aux4(self):
        for channel in range(26):
            sock=MagicMock()
            with patch.object(bridge.socket,'socket') as factory, patch.object(bridge,'query',side_effect=[True,0x8000,0x8258]):
                factory.return_value.__enter__.return_value=sock
                self.assertEqual(bridge.write_send(channel,-60), -60)
                packet=sock.sendto.call_args.args[0]
                self.assertEqual(packet[2],3)
                self.assertEqual(struct.unpack('>HH',packet[3:-2]),(0x50+channel*0x3e,0x8258))
        with patch.object(bridge.socket,'socket'),patch.object(bridge,'query',side_effect=[True,0,123]):
            with self.assertRaises(TimeoutError): bridge.write_send(0,-60)

    def test_revocation_prevents_packet_transmission(self):
        def reject(): raise PermissionError('revoked')
        with patch.object(bridge.socket,'socket') as factory:
            with self.assertRaises(PermissionError): bridge.write_send(0,-60,reject)
            factory.return_value.__enter__.return_value.sendto.assert_not_called()

class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=bridge.ThreadingHTTPServer(('127.0.0.1',0),bridge.Handler)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close()
    def setUp(self):
        bridge.SESSIONS.clear()
        self.lan=patch.object(bridge,'LAN_IP','192.168.0.18');self.lan.start();self.addCleanup(self.lan.stop)
        self.state=patch.object(bridge,'STATE',{'connected':True,'aux':4,'channels':[{'id':i,'db':-60} for i in range(26)]});self.state.start();self.addCleanup(self.state.stop)
        self.updated=patch.object(bridge,'UPDATED',time.monotonic());self.updated.start();self.addCleanup(self.updated.stop)
    def request(self,path,body=None,host='192.168.0.18:8768',token=None,admin=False,origin=True):
        conn=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=3)
        headers={'Host':host}
        if token: headers['Authorization']='Bearer '+token
        if admin: headers['X-Axios-Token']=bridge.TOKEN
        if body is not None:
            headers['Content-Type']='application/json'
            if origin: headers['Origin']='http://'+host
        conn.request('POST' if body is not None else 'GET',path,body=json.dumps(body) if body is not None else None,headers=headers)
        response=conn.getresponse();raw=response.read();status=response.status;conn.close()
        try: result=json.loads(raw)
        except ValueError: result={}
        return status,result
    def session(self):
        return bridge.new_session({'name':'Teste','aux':4,'ownChannel':5})
    def test_lan_requires_individual_session_and_never_exposes_admin(self):
        self.assertEqual(self.request('/api/state')[0],403)
        self.assertEqual(self.request('/api/admin')[0],403)
        self.assertEqual(self.request('/admin.html')[0],403)
        self.assertEqual(self.request('/bridge.py')[0],404)
        session=self.session()
        status,state=self.request('/api/state',token=session['token'])
        self.assertEqual(status,200);self.assertEqual(state['aux'],4);self.assertEqual(state['ownChannel'],5)
        self.assertNotIn('writeToken',state)
    def test_invalid_aux_and_missing_origin_never_write(self):
        session=self.session()
        with patch.object(bridge,'write_send') as write:
            self.assertEqual(self.request('/api/send',{'channel':0,'aux':3,'db':-50},token=session['token'])[0],400)
            self.assertEqual(self.request('/api/send',{'channel':0,'aux':4,'db':-50},token=session['token'],origin=False)[0],403)
            write.assert_not_called()
    def test_session_can_write_assigned_aux_but_revocation_blocks_read_and_write(self):
        session=self.session()
        with patch.object(bridge,'write_send',return_value=-50) as write:
            self.assertEqual(self.request('/api/send',{'channel':25,'aux':4,'db':-50},token=session['token'])[0],200)
            self.assertEqual(write.call_args.args[:2],(25,-50))
        bridge.revoke_session(session['id'])
        with patch.object(bridge,'write_send') as write:
            self.assertEqual(self.request('/api/state',token=session['token'])[0],403)
            self.assertEqual(self.request('/api/send',{'channel':0,'aux':4,'db':-50},token=session['token'])[0],403)
            write.assert_not_called()
    def test_expired_session_is_rejected(self):
        session=self.session();bridge.SESSIONS[session['id']]['expires']=time.monotonic()-1
        self.assertEqual(self.request('/api/state',token=session['token'])[0],403)
    def test_local_admin_create_and_revoke(self):
        status,result=self.request('/api/admin/create',{'name':'Ana','aux':4,'ownChannel':2},host='127.0.0.1:8768',admin=True)
        self.assertEqual(status,201);self.assertIn('#session=',result['link'])
        status,_=self.request('/api/admin/revoke',{'id':result['id']},host='127.0.0.1:8768',admin=True)
        self.assertEqual(status,200)
    def test_stale_connection_blocks_before_hardware(self):
        session=self.session()
        with patch.object(bridge,'UPDATED',0),patch.object(bridge,'query') as query:
            self.assertEqual(self.request('/api/send',{'channel':0,'aux':4,'db':-50},token=session['token'])[0],503)
            query.assert_not_called()

if __name__=='__main__': unittest.main()
