import unittest
import hashlib
import hmac
import socket
from lan_discovery import reply, dns_reply, NAME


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
