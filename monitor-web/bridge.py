"""Local AUX3/AUX4 diagnostic. Per-AUX sessions with local administrator and optional LAN listener."""
import argparse
import ipaddress
import json
import math
import secrets
import socket
import struct
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

TARGET = ('192.168.0.19', 8086)
AUXS = (3, 4)
REGS = {aux: [0x40 + ch * 0x3e + 0x0d + aux - 1 for ch in range(26)] for aux in AUXS}
ALL_REGS = frozenset(reg for regs in REGS.values() for reg in regs)
ROOT = Path(__file__).resolve().parent
LOCK = threading.Lock()
WRITE_LOCK = threading.Lock()
TOKEN = secrets.token_urlsafe(32)
SESSIONS = {}
LAN_IP = None
BUSY = threading.BoundedSemaphore(1)
UDP_SOCKET = None
STATE = {aux: {'connected': False, 'aux': aux, 'channels': []} for aux in AUXS}
UPDATED = {aux: 0.0 for aux in AUXS}

def crc(data):
    value = 0xffff
    for byte in data:
        value ^= byte
        for _ in range(8):
            value = (value >> 1) ^ 0xa001 if value & 1 else value >> 1
    return value

def read_frame():
    payload = b''.join(struct.pack('>H', reg) for reg in sorted(ALL_REGS))
    body = bytes([0x80, len(payload) + 3, 0x06]) + payload
    return body + struct.pack('>H', crc(body))

def parse(data):
    if len(data) < 5 or data[0] != 0x80:
        return {}
    offset = 262 if data[1:3] == b'\xff\xff' else data[1]
    if offset < 3 or len(data) != offset + 2:
        return {}
    if crc(data[:offset]) != int.from_bytes(data[offset:], 'big') or data[2] != 6:
        return {}
    payload = data[3:offset]
    if len(payload) % 4:
        return {}
    return {reg: value for reg, value in struct.iter_unpack('>HH', payload) if reg in ALL_REGS}

def request_frame(command, payload):
    body = bytes([128, len(payload) + 3, command]) + payload
    return body + struct.pack('>H', crc(body))

def validate_write(body):
    if not isinstance(body, dict) or set(body) != {'channel', 'aux', 'db'}:
        raise ValueError('Requisição inválida')
    if type(body['channel']) is not int or not 0 <= body['channel'] < 26 or type(body['aux']) is not int or body['aux'] not in AUXS:
        raise ValueError('Somente os 26 envios de entrada para AUX3 ou AUX4 estão liberados')
    db = body['db']
    if type(db) not in (int, float) or not math.isfinite(db) or not -120 <= db <= 0:
        raise ValueError('Volume fora do intervalo permitido')
    return body['channel'], body['aux'], db

def query(sock, packet, register=None, identify=False):
    sock.sendto(packet, TARGET)
    deadline = time.monotonic() + 1.2
    while time.monotonic() < deadline:
        try:
            data, peer = sock.recvfrom(4096)
        except socket.timeout:
            continue
        if peer != TARGET:
            continue
        if identify:
            if len(data) >= 10 and data[0] == 128 and data[2] == 0:
                off = data[1]
                if len(data) == off + 2 and crc(data[:off]) == int.from_bytes(data[off:], 'big') and data[4:6] == b'\xe0\x01':
                    return True
        else:
            values = parse(data)
            if register in values:
                return values[register]
    raise TimeoutError('Mesa não confirmou a operação; confira o valor atual')

def hardware_socket():
    # Called under WRITE_LOCK: polling and every musician share one UDP endpoint.
    global UDP_SOCKET
    if UDP_SOCKET is None:
        UDP_SOCKET = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        UDP_SOCKET.bind(('0.0.0.0', 0))
        UDP_SOCKET.settimeout(.15)
    return UDP_SOCKET

def write_send(channel, aux, db, authorize=lambda: None):
    # Only validated AUX identifiers, never arbitrary registers.
    validate_write({"channel": channel, "aux": aux, "db": db})
    reg = REGS[aux][channel]
    with WRITE_LOCK:
        authorize()
        sock = hardware_socket()
        query(sock, request_frame(0, b'\x00'), identify=True)
        read = request_frame(6, struct.pack('>H', reg))
        original = query(sock, read, register=reg)
        magnitude = 0 if db <= -119.5 else int(math.floor(db * 10 + .5)) + 1200
        target = (original & 0xc000) | magnitude
        sock.sendto(request_frame(3, struct.pack('>HH', reg, target)), TARGET)
        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline:
            actual = query(sock, read, register=reg)
            if actual == target:
                return -120 if actual & 0x3fff == 0 else ((actual & 0x3fff) - 1200) / 10
            time.sleep(.05)
        raise TimeoutError('Valor retornado difere do solicitado; confira a mesa')

def poll():
    global STATE, UPDATED
    while True:
        start = time.monotonic()
        with WRITE_LOCK:
            sock = hardware_socket()
            values = {}
            try:
                sock.sendto(read_frame(), TARGET)
            except OSError:
                time.sleep(1)
                continue
            while time.monotonic() - start < .7:
                try:
                    data, peer = sock.recvfrom(4096)
                except OSError:
                    continue
                if peer == TARGET:
                    values.update(parse(data))
                if len(values) == len(ALL_REGS):
                    break
            for aux in AUXS:
                if not all(reg in values for reg in REGS[aux]):
                    continue
                channels = []
                for index, reg in enumerate(REGS[aux]):
                    magnitude = values[reg] & 0x3fff
                    db = -120 if magnitude == 0 else max(-120, min(10, (magnitude - 1200) / 10))
                    channels.append({'id': index, 'db': db})
                with LOCK:
                    STATE[aux] = {'connected': True, 'aux': aux, 'channels': channels}
                    UPDATED[aux] = time.monotonic()
        time.sleep(max(0, 1 - (time.monotonic() - start)))


def new_session(body):
    if not isinstance(body, dict) or set(body) != {'name', 'aux', 'ownChannel'}:
        raise ValueError('Cadastro inválido')
    if not isinstance(body['name'], str) or not 1 <= len(body['name'].strip()) <= 60:
        raise ValueError('Informe um nome de até 60 caracteres')
    if type(body['aux']) is not int or body['aux'] not in AUXS:
        raise ValueError('Nesta rodada, apenas AUX3 e AUX4 estão habilitados')
    if type(body['ownChannel']) is not int or not 0 <= body['ownChannel'] < 26:
        raise ValueError('Canal próprio inválido')
    with LOCK:
        now = time.monotonic()
        for key in list(SESSIONS):
            if SESSIONS[key]['expires'] <= now or SESSIONS[key]['revoked']:
                del SESSIONS[key]
        if len(SESSIONS) >= 64:
            raise ValueError('Limite de acessos atingido')
        sid = secrets.token_hex(12)
        SESSIONS[sid] = {'id': sid, 'name': body['name'].strip(), 'aux': body['aux'],
                         'ownChannel': body['ownChannel'], 'token': secrets.token_urlsafe(32),
                         'expires': now + 8 * 3600, 'revoked': False}
        return dict(SESSIONS[sid])

def invite_payload(session):
    address = LAN_IP or '127.0.0.1'
    return {'id': session['id'], 'name': session['name'], 'aux': session['aux'],
            'ownChannel': session['ownChannel'],
            'link': 'http://' + address + ':8768/?live=1#session=' + session['token']}

def get_invite(sid):
    with LOCK:
        session = SESSIONS.get(sid)
        if session is None or session['revoked'] or session['expires'] <= time.monotonic():
            raise LookupError('Acesso expirado, revogado ou não encontrado')
        return invite_payload(session)

def session_for(token):
    with LOCK:
        for session in SESSIONS.values():
            if secrets.compare_digest(token, session['token']) and not session['revoked'] and session['expires'] > time.monotonic():
                return dict(session)
    raise PermissionError('Acesso inválido, expirado ou revogado')

def revoke_session(sid):
    # After this returns, no command from this session can still be queued.
    with WRITE_LOCK, LOCK:
        if sid not in SESSIONS:
            raise ValueError('Acesso não encontrado')
        SESSIONS[sid]['revoked'] = True

def fresh_state(aux):
    if type(aux) is not int or aux not in AUXS:
        raise ValueError('AUX inválido')
    with LOCK:
        state = dict(STATE[aux])
        state['channels'] = [dict(c) for c in STATE[aux]['channels']]
        state['connected'] = UPDATED[aux] > 0 and time.monotonic() - UPDATED[aux] < 3
        return state

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def log_message(self, format, *args):
        # No bearer tokens, invite links or request bodies in access logs.
        if self.path.split('?', 1)[0] not in ('/api/state', '/api/admin', '/api/admin/invite'):
            print(self.command, self.path.split('?', 1)[0], flush=True)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
        super().end_headers()

    def valid_host(self):
        allowed = {'127.0.0.1:8768', 'localhost:8768'}
        if LAN_IP:
            allowed.add(LAN_IP + ':8768')
        return self.headers.get('Host') in allowed

    def local_admin(self):
        return self.client_address[0] == '127.0.0.1' and self.headers.get('Host') in ('127.0.0.1:8768', 'localhost:8768')

    def identity(self, requested_aux=None):
        bearer = self.headers.get('Authorization', '')
        if bearer.startswith('Bearer '):
            session = session_for(bearer[7:])
            if requested_aux is not None and session['aux'] != requested_aux:
                raise PermissionError('AUX não autorizado')
            return session
        if self.local_admin():
            aux = 4 if requested_aux is None else requested_aux
            if type(aux) is not int or aux not in AUXS:
                raise ValueError('AUX inválido')
            return {'id': 'operator', 'name': 'Operador', 'aux': aux, 'ownChannel': 0}
        raise PermissionError('Abra o link individual fornecido pelo operador')

    def json_response(self, status, body):
        payload = json.dumps(body, ensure_ascii=True).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_HEAD(self):
        self.send_error(405)

    def do_GET(self):
        if not self.valid_host():
            self.send_error(403)
            return
        path = self.path.split('?', 1)[0]
        try:
            if path == '/api/state':
                params = parse_qs(urlsplit(self.path).query, max_num_fields=4)
                selected = params.get('aux')
                if selected and len(selected) != 1:
                    raise ValueError('AUX inválido')
                requested_aux = int(selected[0]) if selected else None
                identity = self.identity(requested_aux)
                state = fresh_state(identity['aux'])
                state.update({'writableChannels': list(range(26)), 'ownChannel': identity['ownChannel'],
                              'musician': identity['name'], 'isOperator': identity['id'] == 'operator'})
                if identity['id'] == 'operator':
                    state['writeToken'] = TOKEN
                self.json_response(200, state)
            elif path == '/api/admin/invite':
                if not self.local_admin() or not secrets.compare_digest(self.headers.get('X-Axios-Token', ''), TOKEN):
                    raise PermissionError('Administrador local necessário')
                params = parse_qs(urlsplit(self.path).query, max_num_fields=2)
                if set(params) != {'id'} or len(params['id']) != 1:
                    raise ValueError('Identificador inválido')
                try:
                    invite = get_invite(params['id'][0])
                except LookupError as error:
                    self.json_response(404, {'error': str(error)})
                    return
                self.json_response(200, invite)
            elif path == '/api/admin':
                if not self.local_admin():
                    raise PermissionError('Administrador disponível somente neste computador')
                with LOCK:
                    sessions = [{k: v for k, v in session.items() if k not in ('token', 'expires')}
                                for session in SESSIONS.values() if session['expires'] > time.monotonic()]
                self.json_response(200, {'token': TOKEN, 'sessions': sessions, 'lanAddress': LAN_IP,
                                         'connected': any(fresh_state(aux)['connected'] for aux in AUXS), 'availableAux': list(AUXS)})
            elif path in ('/admin.html', '/admin.js', '/vendor/qrcode-generator.js') and not self.local_admin():
                raise PermissionError('Administrador local')
            elif path in ('/', '/index.html', '/monitor.js', '/monitor.css', '/admin.html', '/admin.js', '/vendor/qrcode-generator.js'):
                super().do_GET()
            else:
                self.send_error(404)
        except PermissionError as error:
            self.json_response(403, {'error': str(error)})
        except ValueError as error:
            self.json_response(400, {'error': str(error)})

    def do_POST(self):
        host = self.headers.get('Host')
        if not self.valid_host() or self.headers.get('Origin') != 'http://' + host:
            self.json_response(403, {'error': 'Origem inválida'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 1024 or self.headers.get('Content-Type') != 'application/json':
                raise ValueError('Corpo inválido')
            body = json.loads(self.rfile.read(length))
            path = self.path
            if path in ('/api/admin/create', '/api/admin/revoke'):
                if not self.local_admin() or not secrets.compare_digest(self.headers.get('X-Axios-Token', ''), TOKEN):
                    raise PermissionError('Administrador local necessário')
                if path.endswith('/create'):
                    session = new_session(body)
                    self.json_response(201, invite_payload(session))
                else:
                    if not isinstance(body, dict) or set(body) != {'id'} or not isinstance(body['id'], str):
                        raise ValueError('Revogação inválida')
                    revoke_session(body['id'])
                    self.json_response(200, {'revoked': True})
                return
            if path != '/api/send':
                self.send_error(404)
                return
            channel, aux, db = validate_write(body)
            identity = self.identity(aux)
            if identity['id'] == 'operator' and not secrets.compare_digest(self.headers.get('X-Axios-Token', ''), TOKEN):
                raise PermissionError('Token inválido')
            if identity['aux'] != body['aux']:
                raise PermissionError('AUX não autorizado')
            def authorize():
                if identity['id'] != 'operator':
                    current = self.identity(aux)
                    if current['aux'] != aux:
                        raise PermissionError('AUX não autorizado')
                if not fresh_state(aux)['connected']:
                    raise TimeoutError('Mesa sem resposta recente')
            if not BUSY.acquire(blocking=False):
                self.json_response(409, {'error': 'Outra alteração está sendo confirmada; tente novamente'})
                return
            try:
                actual = write_send(channel, aux, db, authorize)
                with LOCK:
                    for source in STATE[aux]['channels']:
                        if source['id'] == channel:
                            source['db'] = actual
                self.json_response(200, {'confirmed': True, 'channel': channel, 'aux': aux, 'db': actual})
            finally:
                BUSY.release()
        except PermissionError as error:
            self.json_response(403, {'error': str(error)})
        except (ValueError, TypeError) as error:
            self.json_response(400, {'error': str(error)})
        except (OSError, TimeoutError):
            self.json_response(503, {'error': 'Sem confirmação da mesa; confira o valor atual antes de tentar novamente'})

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--lan', help='IPv4 local para atender os celulares, além do administrador localhost')
    args = parser.parse_args()
    if args.lan:
        address = ipaddress.ip_address(args.lan)
        if address.version != 4 or not address.is_private or address.is_loopback or address.is_unspecified:
            parser.error('Use o IPv4 privado deste computador')
        LAN_IP = str(address)
    # Bind all requested sockets before starting any background task.
    servers = [ThreadingHTTPServer(('127.0.0.1', 8768), Handler)]
    if LAN_IP:
        servers.append(ThreadingHTTPServer((LAN_IP, 8768), Handler))
    threading.Thread(target=poll, daemon=True).start()
    for server in servers[1:]:
        threading.Thread(target=server.serve_forever, daemon=True).start()
    print('Admin: http://127.0.0.1:8768/admin.html', flush=True)
    print('Monitor: http://127.0.0.1:8768/?live=1', flush=True)
    try:
        servers[0].serve_forever()
    except KeyboardInterrupt:
        pass
