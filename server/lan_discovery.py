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


def lan_address(ip):
    return ipaddress.ip_address(ip).is_private and not ip.startswith(
        ('0.', '127.', '198.18.', '198.19.', '169.254.'))


def interfaces():
    return {ip for ip in socket.gethostbyname_ex(socket.gethostname())[2] if lan_address(ip)}


def reply(packet, ip, bindings):
    match = re.fullmatch(rb'XB1 ([0-9a-f:]{17}) ([0-9a-f]{32})',packet)
    if not match:
        return None
    entry = bindings.get(match[1].decode()) if isinstance(bindings, dict) else None
    key = entry.get('proof') if isinstance(entry, dict) else None
    if not isinstance(key, str) or not key:
        return None
    prefix = packet + b' ' + ip.encode()
    return prefix + b' ' + hmac.new(key.encode(), prefix, hashlib.sha256).hexdigest().encode()


def dns_reply(packet, ip):
    if len(packet)<12 or packet[2]&128 or not packet[12:].lower().startswith(QUERY):
        return None
    return (packet[:2]+struct.pack('!5H',0x8400,0,1,0,0)+NAME+
            struct.pack('!HHIH',1,0x8001,15,4)+socket.inet_aton(ip))


def update_memberships(dns, joined, current):
    # On a hotspot change the old interface may already have gone away.
    for ip in joined - current:
        try:
            dns.setsockopt(socket.IPPROTO_IP, socket.IP_DROP_MEMBERSHIP,
                           socket.inet_aton(GROUP) + socket.inet_aton(ip))
        except OSError:
            pass
    joined.intersection_update(current)
    for ip in current - joined:
        try:
            dns.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                           socket.inet_aton(GROUP) + socket.inet_aton(ip))
        except OSError:
            continue  # retry on the next refresh, even if the IP didn't change
        joined.add(ip)


def serve():
    # The web server can outlive a failed discovery bind. Recover independently
    # instead of leaving the device searching until the operator restarts 8088.
    backoff = 1
    while True:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp, \
                    socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as dns:
                _listen(udp, dns)
        except OSError as exc:
            print("Discovery socket retry:", type(exc).__name__, file=sys.stderr)
            time.sleep(backoff)
            backoff = min(15, backoff * 2)


def _listen(udp, dns):
    udp.bind(('',PORT))
    sockets=[udp]
    dns.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    try:
        dns.bind(('',5353))
        sockets.append(dns)
    except OSError:
        dns.close()
    joined=set()
    next_check=0
    while True:
        ready = select.select(sockets, [], [], 1)[0]
        try:
            if time.monotonic()>=next_check:
                next_check=time.monotonic()+4
                if dns in sockets:
                    update_memberships(dns, joined, interfaces())
            for sock in ready:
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
                # Route selection is current even while Windows is refreshing its
                # hostname cache. Keep discovery restricted to local interfaces.
                if ip != '127.0.0.1' and not lan_address(ip):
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
