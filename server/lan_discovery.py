"""LAN-only discovery. A DNS answer is a hint, never authorization."""
import hashlib
import hmac
import ipaddress
import json
import re
import select
import socket
import struct
import sys
import time
from pathlib import Path

PORT = 38088
GROUP = '224.0.0.251'
NAME = b'\x07xiaoban\x05local\x00'
QUERY = NAME + b'\x00\x01'
BINDINGS = Path(__file__).resolve().parents[2]/'data/knowledge-dev/bindings.json'


def interfaces():
    return {ip for ip in socket.gethostbyname_ex(socket.gethostname())[2]
            if ipaddress.ip_address(ip).is_private and not ip.startswith(('127.', '198.18.', '198.19.', '169.254.'))}


def reply(packet, ip, bindings):
    match = re.fullmatch(rb'XB1 ([0-9a-f:]{17}) ([0-9a-f]{32})',packet)
    if not match:
        return None
    key = bindings.get(match[1].decode(),{}).get('proof')
    if not key:
        return None
    prefix = packet + b' ' + ip.encode()
    return prefix + b' ' + hmac.new(key.encode(), prefix, hashlib.sha256).hexdigest().encode()


def dns_reply(packet, ip):
    if len(packet)<12 or packet[2]&128 or not packet[12:].lower().startswith(QUERY):
        return None
    return (packet[:2]+struct.pack('!5H',0x8400,0,1,0,0)+NAME+
            struct.pack('!HHIH',1,0x8001,15,4)+socket.inet_aton(ip))


def serve():
    udp=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    udp.bind(('',PORT))
    sockets=[udp]
    dns=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    dns.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    try:
        dns.bind(('',5353))
        sockets.append(dns)
    except OSError:
        dns.close()
    active=set()
    next_check=0
    while True:
        try:
            if time.monotonic()>=next_check:
                next_check=time.monotonic()+4
                current=interfaces()
                if dns in sockets:
                    for ip in current-active:
                        try:
                            dns.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,
                                           socket.inet_aton(GROUP)+socket.inet_aton(ip))
                        except OSError:
                            continue
                active=current
            for sock in select.select(sockets,[],[],1)[0]:
                data,peer=sock.recvfrom(1500)
                if not ipaddress.ip_address(peer[0]).is_private:
                    continue
                if sock is dns and (len(data)<12 or not data[12:].lower().startswith(QUERY)):
                    continue
                if sock is udp and not data.startswith(b'XB1 '):
                    continue
                with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as route:
                    route.connect(peer)
                    ip=route.getsockname()[0]
                if ip not in active and ip!='127.0.0.1':
                    continue
                if sock is dns:
                    response=dns_reply(data,ip)
                else:
                    response=reply(data,ip,json.loads(BINDINGS.read_text('utf8')))
                if response:
                    sock.sendto(response,peer)
        except (OSError,ValueError) as exc:
            print('Discovery retry:', type(exc).__name__,file=sys.stderr)
            time.sleep(.2)
