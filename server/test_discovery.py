import unittest
import hashlib
import hmac
import socket
from unittest.mock import MagicMock, Mock, patch
from lan_discovery import reply, dns_reply, NAME, update_memberships, lan_address, serve


class DiscoveryTest(unittest.TestCase):
    def test_bound(self):
        mac='02:00:00:00:00:01'
        query=b'XB1 '+mac.encode()+b' '+b'1'*32
        keys={mac:{'proof':'fake_test_key'}}
        for ip in ('192.168.11.237','172.20.10.3','10.1.2.3'):
            response=reply(query,ip,keys)
            data,sig=response.rsplit(b' ',1)
            self.assertEqual(data,query+b' '+ip.encode())
            self.assertTrue(hmac.compare_digest(sig,hmac.new(b'fake_test_key',data,hashlib.sha256).hexdigest().encode()))
            self.assertNotEqual(sig,reply(query[:-1]+b'2',ip,keys).rsplit(b' ',1)[1])
        self.assertIsNone(reply(query,'127.0.0.1',{}))
        self.assertIsNone(reply(query+b'bad','127.0.0.1',keys))

    def test_dns(self):
        req=b'xx'+bytes(10)+NAME+b'\0\1\x80\1'
        ip='172.20.10.3'
        self.assertEqual(dns_reply(req,ip)[-4:],socket.inet_aton(ip))
        self.assertIsNone(dns_reply(req.replace(b'xiaoban',b'foreign'),ip))

    def test_retry_membership_after_hotspot_change(self):
        dns = Mock()
        dns.setsockopt.side_effect = [OSError("old adapter gone"), OSError("joining"), None]
        joined = {"192.168.1.2"}
        current = {"172.20.10.3"}
        update_memberships(dns, joined, current)
        self.assertFalse(joined)
        update_memberships(dns, joined, current)
        self.assertEqual(joined, current)
        update_memberships(dns, joined, current)
        self.assertEqual(dns.setsockopt.call_count, 3)
        self.assertEqual(dns.setsockopt.call_args.args[1], socket.IP_ADD_MEMBERSHIP)
        self.assertTrue(lan_address("172.20.10.3"))
        for ip in ("0.0.0.0", "127.0.0.1", "169.254.1.3", "198.18.0.1", "8.8.8.8"):
            self.assertFalse(lan_address(ip))

    def test_bad_binding_does_not_kill_discovery(self):
        mac = "02:00:00:00:00:01"
        packet = f"XB1 {mac} ".encode() + b"0"*32
        for bindings in (None, [], {mac: None}, {mac: {"proof": 3}}):
            self.assertIsNone(reply(packet, "172.20.10.3", bindings))

    def test_busy_discovery_port_retries_with_fresh_sockets(self):
        sockets = [MagicMock() for _ in range(4)]
        sockets[0].__enter__.return_value.bind.side_effect = OSError("busy")
        with patch("lan_discovery.socket.socket", side_effect=sockets), \
                patch("lan_discovery.time.sleep") as sleep, \
                patch("lan_discovery.select.select", side_effect=StopIteration), \
                self.assertRaises(StopIteration):
            serve()
        sleep.assert_called_once_with(1)
        sockets[2].__enter__.return_value.bind.assert_called_once_with(("", 38088))
        for sock in sockets:
            sock.__exit__.assert_called_once()
