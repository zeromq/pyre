import ctypes
import socket
import struct
import unittest
from unittest import mock
from pyre import zhelper
from pyre import zbeacon
import zmq
import time

class ZHelperTest(unittest.TestCase):
    
    def test_get_ifaddrs(self):
        ifs = zhelper.get_ifaddrs()
        self.assertIsInstance(ifs, list)
        self.assertIsInstance(ifs[0], dict)
    # end test_get_ifaddrs

    def test_get_ifaddrs_loopback(self):
        ifs = zhelper.get_ifaddrs()
        addrs = []
        for iface in ifs:
            #print(iface)
            for i,v in iface.items():
                #print(i,v)
                # 2 is for ipv4
                if v.get(2):
                    addrs.append(v[2]['addr'])
        self.assertIn('127.0.0.1', addrs)
    # end test_get_ifaddrs_loopback

    def test_get_ifaddrs_null_broadaddr(self):
        class FakeSockAddrIn(ctypes.Structure):
            _fields_ = [
                ("sin_family", ctypes.c_short),
                ("sin_port", ctypes.c_ushort),
                ("sin_addr", ctypes.c_uint32),
                ("sin_zero", ctypes.c_char * 8),
            ]

        class FakeIfaIfu(ctypes.Union):
            _fields_ = [
                ("ifu_broadaddr", ctypes.c_void_p),
                ("ifu_dstaddr", ctypes.c_void_p),
            ]

        class FakeIfaddrs(ctypes.Structure):
            _fields_ = [
                ("ifa_next", ctypes.c_void_p),
                ("ifa_name", ctypes.c_char_p),
                ("ifa_flags", ctypes.c_uint),
                ("ifa_addr", ctypes.c_void_p),
                ("ifa_netmask", ctypes.c_void_p),
                ("ifa_ifu", FakeIfaIfu),
                ("ifa_data", ctypes.c_void_p),
            ]

        addr = FakeSockAddrIn(
            sin_family=socket.AF_INET,
            sin_port=0,
            sin_addr=struct.unpack("=I", socket.inet_aton("172.17.0.2"))[0],
        )
        netmask = FakeSockAddrIn(
            sin_family=socket.AF_INET,
            sin_port=0,
            sin_addr=struct.unpack("=I", socket.inet_aton("255.255.0.0"))[0],
        )
        broadaddr = FakeSockAddrIn(
            sin_family=socket.AF_INET,
            sin_port=0,
            sin_addr=struct.unpack("=I", socket.inet_aton("172.17.255.255"))[0],
        )
        fake_ifa_with_broad = FakeIfaddrs(
            ifa_next=None,
            ifa_name=b"eth1",
            ifa_flags=0x2,
            ifa_addr=ctypes.addressof(addr),
            ifa_netmask=ctypes.addressof(netmask),
            ifa_ifu=FakeIfaIfu(ifu_broadaddr=ctypes.addressof(broadaddr)),
            ifa_data=None,
        )
        fake_ifa = FakeIfaddrs(
            ifa_next=ctypes.addressof(fake_ifa_with_broad),
            ifa_name=b"eth0",
            ifa_flags=0x2,  # IFF_BROADCAST with NULL ifu_broadaddr
            ifa_addr=ctypes.addressof(addr),
            ifa_netmask=ctypes.addressof(netmask),
            ifa_ifu=FakeIfaIfu(ifu_broadaddr=None),
            ifa_data=None,
        )

        class FakeLibc(object):
            def getifaddrs(self, ptr_ref):
                ptr_ref.contents.value = ctypes.addressof(fake_ifa)
                return 0

            def freeifaddrs(self, ptr):
                pass

        with mock.patch.object(zhelper, "platform", "linux"), mock.patch.object(
            zhelper, "CDLL", return_value=FakeLibc()
        ):
            ifs = zhelper.get_ifaddrs()

        self.assertEqual(
            ifs,
            [
                {
                    "eth0": {
                        socket.AF_INET: {
                            "addr": "172.17.0.2",
                            "netmask": "255.255.0.0",
                        }
                    }
                },
                {
                    "eth1": {
                        socket.AF_INET: {
                            "addr": "172.17.0.2",
                            "netmask": "255.255.0.0",
                            "broadcast": "172.17.255.255",
                        }
                    }
                },
            ],
        )

# end ZHelperTest

if __name__ == '__main__':
    unittest.main()

