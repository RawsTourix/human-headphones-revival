"""Fingerprint the three local specimens. Narrow v2 check for these APKs only."""
import hashlib
import json
import math
import struct
import sys
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from androguard.core.apk import APK
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from loguru import logger

logger.remove()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def content_digest(data):
    # APK Signature Scheme v2, 1 MiB chunks per section, no ZIP64/comment.
    e = len(data) - 22
    if data[e:e+4] != b'PK\x05\x06' or data[-2:] != bytes(2):
        raise ValueError('unexpected EOCD')
    cd = struct.unpack_from('<I', data, e+16)[0]
    size = struct.unpack_from('<Q', data, cd-24)[0]
    start = cd - size - 8
    if (data[cd-16:cd] != b'APK Sig Block 42' or start < 0 or
            struct.unpack_from('<Q', data, start)[0] != size):
        raise ValueError('bad signing block')
    end = data[e:e+16] + struct.pack('<I', start) + data[-2:]
    chunks = []
    for section in (data[:start], data[cd:e], end):
        for offset in range(0, len(section), 1 << 20):
            block = section[offset:offset+(1 << 20)]
            chunks.append(hashlib.sha512(struct.pack('<BI', 0xa5, len(block)) + block).digest())
    return hashlib.sha512(struct.pack('<BI', 0x5a, len(chunks)) + b''.join(chunks)).digest()


def verify(apk, data):
    apk.parse_v2_signing_block()
    signer, = apk._v2_signing_data
    signed = signer.signed_data
    (algorithm, signature), = signer.signatures
    if algorithm != 0x104 or signed.digests != [(algorithm, content_digest(data))]:
        raise ValueError('unexpected algorithm or content digest')
    cert = signed.certificates[0]
    key = x509.load_der_x509_certificate(cert).public_key()
    if key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo) != signer.public_key:
        raise ValueError('signer mismatch')
    key.verify(signature, signed._bytes, padding.PKCS1v15(), hashes.SHA512())
    return sha(cert)


def inspect(path):
    raw = Path(path).read_bytes()
    apk = APK(raw, raw=True)
    with ZipFile(path) as z:
        if z.testzip() or len(set(z.namelist())) != len(z.namelist()):
            raise ValueError('CRC or duplicate entry')
        files = {n: sha(z.read(n)) for n in sorted(z.namelist())}
        result = dict(package=apk.get_package(), version=apk.get_androidversion_name(),
                      code=int(apk.get_androidversion_code()), sdk=[apk.get_min_sdk_version(),
                      apk.get_target_sdk_version()], size=len(raw), sha256=sha(raw),
                      v2_verified_cert_sha256=verify(apk, raw), v3_present=apk.is_signed_v3(),
                      entries=len(files), services=sorted(apk.get_services()),
                      activities=len(apk.get_activities()), permissions=sorted(apk.get_permissions()),
                      components={n: h for n, h in files.items() if n.endswith(('.dex', '.so', '.bin'))
                                  or n in ('AndroidManifest.xml', 'resources.arsc', 'res/raw/readme.txt')})
        result['manifest_backup'] = {k: apk.get_attribute_value('application', k)
                                     for k in ('allowBackup', 'fullBackupContent')}
        props = z.read('assets/crashlytics-build.properties').decode().splitlines()
        result['build_timestamp_comment'] = next(line[1:] for line in props
                                                 if line.startswith('#') and line[-4:].isdigit())
        for module in ('firebase-analytics', 'firebase-core'):
            lines = z.read(module + '.properties').decode().splitlines()
            result[module] = next(s.split('=', 1)[1] for s in lines if s.startswith('version='))
        for group in ('lib/', 'assets/', 'res/raw/'):
            items = [(k, v) for k, v in files.items() if k.startswith(group)]
            result[group] = [len(items), sha(json.dumps(items).encode())]
        for name in files:
            if name.endswith('airoha_bootcode.bin'):
                b = z.read(name)
                result['boot'] = dict(size=len(b), entropy_bits_per_byte=round(
                    sum((n/len(b))*math.log2(len(b)/n) for n in Counter(b).values()), 5),
                    zero=b.count(0), ff=b.count(255), blocks256=len(set(
                        b[i:i+256] for i in range(0, len(b), 256))))
        return result


if __name__ == '__main__':
    print(json.dumps(sorted(map(inspect, sys.argv[1:]), key=lambda d: d['code']), indent=2))
