"""Local read-only AUX4 diagnostic. No write command or LAN HTTP listener."""
import json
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

    def do_GET(self):
        if self.headers.get('Host') not in ('127.0.0.1:8768', 'localhost:8768'):
            self.send_error(403)
            return
        path = self.path.split('?', 1)[0]
        if path == '/api/state':
            with LOCK:
                state = dict(STATE)
                state['connected'] = UPDATED > 0 and time.monotonic() - UPDATED < 3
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

if __name__ == '__main__':
    threading.Thread(target=poll, daemon=True).start()
    print('AUX4 read-only: http://127.0.0.1:8768/?live=1', flush=True)
    ThreadingHTTPServer(('127.0.0.1', 8768), Handler).serve_forever()
