"""Local AUX4 diagnostic. Only CH1 -> AUX4 can be written; loopback HTTP."""
import json
import math
import secrets
import socket
import struct
import threading
import time
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

TARGET = ('192.168.0.19', 8086)
REGS = [0x40 + ch * 0x3e + 0x10 for ch in range(26)]
ROOT = Path(__file__).resolve().parent
LOCK = threading.Lock()
WRITE_LOCK = threading.Lock()
TOKEN = secrets.token_urlsafe(32)
STATE = {'connected': False, 'aux': 4, 'channels': []}
UPDATED = 0.0

def crc(data):
    value = 0xffff
    for byte in data:
        value ^= byte
        for _ in range(8):
            value = (value >> 1) ^ 0xa001 if value & 1 else value >> 1
    return value

def read_frame():
    payload = b''.join(struct.pack('>H', reg) for reg in REGS)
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
    return {reg: value for reg, value in struct.iter_unpack('>HH', payload) if reg in REGS}

def request_frame(command, payload):
    body = bytes([128, len(payload) + 3, command]) + payload
    return body + struct.pack('>H', crc(body))

def validate_write(body):
    if not isinstance(body, dict) or set(body) != {'channel', 'aux', 'db'}:
        raise ValueError('Requisição inválida')
    if type(body['channel']) is not int or body['channel'] != 0 or type(body['aux']) is not int or body['aux'] != 4:
        raise ValueError('Somente CH1 → AUX4 está liberado')
    db = body['db']
    if type(db) not in (int, float) or not math.isfinite(db) or not -120 <= db <= 0:
        raise ValueError('Volume fora do intervalo permitido')
    return db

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

def write_ch1(db):
    # The register and destination are constants, never supplied by the browser.
    with WRITE_LOCK, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(('0.0.0.0', 0))
        sock.settimeout(.12)
        query(sock, request_frame(0, b'\x00'), identify=True)
        read = request_frame(6, struct.pack('>H', 0x50))
        original = query(sock, read, register=0x50)
        magnitude = 0 if db <= -119.5 else int(math.floor(db * 10 + .5)) + 1200
        target = (original & 0xc000) | magnitude
        sock.sendto(request_frame(3, struct.pack('>HH', 0x50, target)), TARGET)
        actual = query(sock, read, register=0x50)
        if actual != target:
            raise TimeoutError('Valor retornado difere do solicitado; confira a mesa')
        return -120 if actual & 0x3fff == 0 else ((actual & 0x3fff) - 1200) / 10

def poll():
    global STATE, UPDATED
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(('0.0.0.0', 0))
        sock.settimeout(.15)
        while True:
            start = time.monotonic()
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
                if len(values) == len(REGS):
                    break
            if len(values) == len(REGS):
                channels = []
                for index, reg in enumerate(REGS):
                    magnitude = values[reg] & 0x3fff
                    db = -120 if magnitude == 0 else max(-120, min(10, (magnitude - 1200) / 10))
                    channels.append({'id': index, 'db': db})
                with LOCK:
                    STATE = {'connected': True, 'aux': 4, 'channels': channels}
                    UPDATED = time.monotonic()
            time.sleep(max(0, 1 - (time.monotonic() - start)))

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, format, *args):
        if self.path != '/api/state':
            super().log_message(format, *args)

    def do_GET(self):
        if self.headers.get('Host') not in ('127.0.0.1:8768', 'localhost:8768'):
            self.send_error(403)
            return
        path = self.path.split('?', 1)[0]
        if path == '/api/state':
            with LOCK:
                state = dict(STATE)
                state['connected'] = UPDATED > 0 and time.monotonic() - UPDATED < 3
                state['writeToken'] = TOKEN
                state['writableChannels'] = [0]
            payload = json.dumps(state).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        elif path in ('/', '/index.html', '/monitor.js', '/monitor.css'):
            super().do_GET()
        else:
            self.send_error(404)

    def do_POST(self):
        host = self.headers.get('Host')
        origin = self.headers.get('Origin')
        if host not in ('127.0.0.1:8768', 'localhost:8768') or origin != 'http://' + host or not secrets.compare_digest(self.headers.get('X-Axios-Token', ''), TOKEN):
            self.send_error(403)
            return
        if self.path != '/api/send':
            self.send_error(404)
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 256 or self.headers.get('Content-Type') != 'application/json':
                raise ValueError('Corpo inválido')
            body = json.loads(self.rfile.read(length))
            db = validate_write(body)
        except (ValueError, TypeError):
            self.send_error(400)
            return
        with LOCK:
            fresh = UPDATED > 0 and time.monotonic() - UPDATED < 3
        if not fresh:
            self.send_error(503, 'Mesa sem resposta recente')
            return
        try:
            actual = write_ch1(db)
            with LOCK:
                for channel in STATE['channels']:
                    if channel['id'] == 0:
                        channel['db'] = actual
            payload = json.dumps({'confirmed': True, 'channel': 0, 'aux': 4, 'db': actual}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except (OSError, TimeoutError):
            self.send_error(503, 'Sem confirmacao da mesa; confira o valor atual')

if __name__ == '__main__':
    threading.Thread(target=poll, daemon=True).start()
    print('AUX4 / CH1 test: http://127.0.0.1:8768/?live=1', flush=True)
    ThreadingHTTPServer(('127.0.0.1', 8768), Handler).serve_forever()
