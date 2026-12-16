import http.client
import json
import struct
import threading
import time
import unittest
from unittest.mock import patch, MagicMock
import bridge

class ProtocolTests(unittest.TestCase):
    def test_only_aux3_and_aux4_registers_are_requested(self):
        frame = bridge.read_frame()
        self.assertEqual(frame[2], 6)
        self.assertEqual(list(struct.unpack('>52H', frame[3:-2])), sorted([0x4f+i*0x3e for i in range(26)]+[0x50+i*0x3e for i in range(26)]))

    def test_bad_crc_and_unrelated_registers_are_rejected(self):
        body = bytes([128,11,6])+struct.pack('>HHHH',0x50,600,0x4d,1200)
        packet = body+struct.pack('>H',bridge.crc(body))
        self.assertEqual(bridge.parse(packet), {0x50:600})
        self.assertEqual(bridge.parse(packet[:-1]+bytes([packet[-1]^1])), {})
        self.assertEqual(bridge.parse(packet+b'\x00'), {})

    def test_rejects_other_aux_and_invalid_levels(self):
        for body in ({'channel':26,'aux':4,'db':-10},{'channel':0,'aux':2,'db':-10},{'channel':0,'aux':4,'db':float('nan')},{'channel':0,'aux':4,'db':1},{'channel':False,'aux':4,'db':-10},{'channel':0,'aux':4,'db':-10,'reg':80}):
            with self.assertRaises(ValueError): bridge.validate_write(body)
        for channel in range(26):
            self.assertEqual(bridge.validate_write({'channel':channel,'aux':4,'db':-60}), (channel,4,-60))

    def test_each_channel_write_preserves_flags_and_uses_only_aux4(self):
        for channel in range(26):
            sock=MagicMock()
            with patch.object(bridge,'hardware_socket',return_value=sock), patch.object(bridge,'query',side_effect=[True,0x8000,0x8258]):
                self.assertEqual(bridge.write_send(channel,4,-60), -60)
                packet=sock.sendto.call_args.args[0]
                self.assertEqual(packet[2],3)
                self.assertEqual(struct.unpack('>HH',packet[3:-2]),(0x50+channel*0x3e,0x8258))
        with patch.object(bridge,'hardware_socket'),patch.object(bridge,'query',side_effect=[True,0]+[123]*100):
            with self.assertRaises(TimeoutError): bridge.write_send(0,4,-60)

    def test_revocation_prevents_packet_transmission(self):
        def reject(): raise PermissionError('revoked')
        with patch.object(bridge,'hardware_socket') as get_socket:
            with self.assertRaises(PermissionError): bridge.write_send(0,4,-60,reject)
            get_socket.assert_not_called()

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
        self.state=patch.object(bridge,'STATE',{aux:{'connected':True,'aux':aux,'channels':[{'id':i,'db':-30 if aux==3 else -60} for i in range(26)]} for aux in bridge.AUXS});self.state.start();self.addCleanup(self.state.stop)
        self.updated=patch.object(bridge,'UPDATED',{aux:time.monotonic() for aux in bridge.AUXS});self.updated.start();self.addCleanup(self.updated.stop)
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
    def session(self,aux=4):
        return bridge.new_session({'name':'Teste','aux':aux,'ownChannel':5})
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
            self.assertEqual(self.request('/api/send',{'channel':0,'aux':3,'db':-50},token=session['token'])[0],403)
            self.assertEqual(self.request('/api/send',{'channel':0,'aux':4,'db':-50},token=session['token'],origin=False)[0],403)
            write.assert_not_called()
    def test_session_can_write_assigned_aux_but_revocation_blocks_read_and_write(self):
        session=self.session()
        with patch.object(bridge,'write_send',return_value=-50) as write:
            self.assertEqual(self.request('/api/send',{'channel':25,'aux':4,'db':-50},token=session['token'])[0],200)
            self.assertEqual(write.call_args.args[:3],(25,4,-50))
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
        with patch.object(bridge,'UPDATED',{aux:0 for aux in bridge.AUXS}),patch.object(bridge,'query') as query:
            self.assertEqual(self.request('/api/send',{'channel':0,'aux':4,'db':-50},token=session['token'])[0],503)
            query.assert_not_called()

    def test_each_aux_isolated_for_both_read_and_write(self):
        sessions={aux:self.session(aux) for aux in (3,4)}
        for aux in (3,4):
            other=7-aux
            token=sessions[aux]['token']
            status,state=self.request('/api/state',token=token)
            self.assertEqual(status,200);self.assertEqual(state['aux'],aux)
            self.assertEqual(state['channels'][0]['db'],-30 if aux==3 else -60)
            with patch.object(bridge,'write_send') as write:
                self.assertEqual(self.request('/api/state?aux='+str(other),token=token)[0],403)
                self.assertEqual(self.request('/api/send',{'channel':2,'aux':other,'db':-50},token=token)[0],403)
                write.assert_not_called()
            with patch.object(bridge,'write_send',return_value=-50) as write:
                self.assertEqual(self.request('/api/send',{'channel':2,'aux':aux,'db':-50},token=token)[0],200)
                self.assertEqual(write.call_args.args[:3],(2,aux,-50))
        bridge.revoke_session(sessions[3]['id'])
        self.assertEqual(self.request('/api/state',token=sessions[3]['token'])[0],403)
        self.assertEqual(self.request('/api/state',token=sessions[4]['token'])[0],200)

    def test_operator_can_select_aux_but_other_aux_and_malformed_are_rejected(self):
        self.assertEqual(self.request('/api/state?aux=3',host='127.0.0.1:8768')[1]['aux'],3)
        self.assertEqual(self.request('/api/state?aux=2',host='127.0.0.1:8768')[0],400)
        self.assertEqual(self.request('/api/state?aux=3&aux=4',host='127.0.0.1:8768')[0],400)

    def test_concurrent_write_is_rejected_without_queueing(self):
        session=self.session(3)
        bridge.BUSY.acquire()
        try:
            with patch.object(bridge,'write_send') as write:
                self.assertEqual(self.request('/api/send',{'channel':0,'aux':3,'db':-50},token=session['token'])[0],409)
                write.assert_not_called()
        finally:
            bridge.BUSY.release()

    def test_admin_recovers_the_same_invite_after_other_accesses_are_created(self):
        first=self.session(3)
        second=self.session(4)
        path='/api/admin/invite?id='+first['id']
        status,invite=self.request(path,host='127.0.0.1:8768',admin=True)
        self.assertEqual(status,200);self.assertEqual(invite['aux'],3)
        self.assertTrue(invite['link'].endswith('#session='+first['token']))
        self.assertNotIn(second['token'],invite['link'])
        self.assertEqual(self.request(path,host='127.0.0.1:8768',admin=True)[1]['link'],invite['link'])
        self.assertEqual(self.request(path,host='127.0.0.1:8768')[0],403)
        self.assertEqual(self.request(path,token=first['token'],admin=True)[0],403)
        self.assertEqual(self.request('/api/admin/invite?id=missing',host='127.0.0.1:8768',admin=True)[0],404)
        bridge.revoke_session(first['id'])
        self.assertEqual(self.request(path,host='127.0.0.1:8768',admin=True)[0],404)
        self.assertEqual(self.request('/api/admin/invite?id='+second['id'],host='127.0.0.1:8768',admin=True)[0],200)

    def test_expired_access_has_no_recoverable_invite(self):
        session=self.session(3)
        bridge.SESSIONS[session['id']]['expires']=time.monotonic()-1
        self.assertEqual(self.request('/api/admin/invite?id='+session['id'],host='127.0.0.1:8768',admin=True)[0],404)

class Aux3MappingTests(unittest.TestCase):
    def test_all_aux3_writes_use_adjacent_register_without_changing_flags(self):
        for channel in range(26):
            with patch.object(bridge,'hardware_socket') as get_socket,patch.object(bridge,'query',side_effect=[True,0xc000,0xc258]):
                self.assertEqual(bridge.write_send(channel,3,-60),-60)
                packet=get_socket.return_value.sendto.call_args.args[0]
                self.assertEqual(struct.unpack('>HH',packet[3:-2]),(0x4f+channel*0x3e,0xc258))

class ConfirmationTests(unittest.TestCase):
    def test_old_read_after_write_is_not_premature_confirmation(self):
        with patch.object(bridge,'hardware_socket'),patch.object(bridge,'query',side_effect=[True,0,0,600]):
            self.assertEqual(bridge.write_send(0,3,-60),-60)

class SharedSocketTests(unittest.TestCase):
    def test_hardware_reuses_one_socket_for_both_aux(self):
        with patch.object(bridge,'UDP_SOCKET',None),patch.object(bridge.socket,'socket') as factory:
            first=bridge.hardware_socket();second=bridge.hardware_socket()
            self.assertIs(first,second)
            factory.assert_called_once()
            factory.return_value.bind.assert_called_once_with(('0.0.0.0',0))

if __name__=='__main__': unittest.main()
