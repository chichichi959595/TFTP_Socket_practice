# 測試用 TFTP client（不用交）：支援 wrap to zero，不需要任何 input
# 用法: python3 client.py get|put <本機檔案> [遠端檔名]
import socket
import struct
import sys

SERVER = ('127.0.0.1', 6699)


def request(s, opcode, name):
    # RRQ/WRQ: opcode | filename | 0 | "octet" | 0
    s.sendto(struct.pack('!H', opcode) + name.encode() + b'\x00octet\x00', SERVER)


def get(local, remote):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(5)
    request(s, 1, remote)
    expect, total, wraps = 1, 0, 0
    with open(local, 'wb') as f:
        while True:
            data, addr = s.recvfrom(1024)
            op, blk = struct.unpack('!HH', data[:4])
            if op == 5:
                sys.exit(f'ERROR from server: {data[4:]}')
            if op != 3 or blk != expect:
                sys.exit(f'unexpected packet op={op} block={blk}, expected block {expect}')
            if blk == 0:
                wraps += 1
            f.write(data[4:])
            total += 1
            s.sendto(struct.pack('!HH', 4, blk), addr)   # ACK 送回 server 的新 port (TID)
            expect = (expect + 1) % 65536
            if len(data) < 516:
                break
    print(f'GET ok: {total} blocks, wrapped to 0 {wraps} time(s)')


def put(local, remote):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(5)
    request(s, 2, remote)
    data, addr = s.recvfrom(1024)
    if struct.unpack('!HH', data[:4]) != (4, 0):
        sys.exit(f'expected ACK 0, got {data[:4]}')
    blk, total, wraps = 1, 0, 0
    with open(local, 'rb') as f:
        while True:
            chunk = f.read(512)
            s.sendto(struct.pack('!HH', 3, blk) + chunk, addr)
            ack, _ = s.recvfrom(1024)
            op, n = struct.unpack('!HH', ack[:4])
            if op != 4 or n != blk:
                sys.exit(f'bad ACK op={op} block={n}, expected {blk}')
            if blk == 0:
                wraps += 1
            total += 1
            blk = (blk + 1) % 65536
            if len(chunk) < 512:
                break
    print(f'PUT ok: {total} blocks, wrapped to 0 {wraps} time(s)')


if __name__ == '__main__':
    mode, local = sys.argv[1], sys.argv[2]
    remote = sys.argv[3] if len(sys.argv) > 3 else 'verybigfile.txt'
    (get if mode == 'get' else put)(local, remote)
