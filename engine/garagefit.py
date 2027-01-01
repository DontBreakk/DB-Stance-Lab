# LOCAL (DB Stance Lab): CAMBER AND TRACK. The game keeps a car's wheel fitment as part words in its record, in the
# wheels.fitment lists (camber, wheel spacing, tyre width and tyre size, whole car, front, rear). Each word's change against the car's own
# factory value: camber in radians (the top toward the middle of the car), spacing in metres (each wheel further out).
# Gathered over the 184 cars of the high-quality model pack (mm-hq, from expcodes' Car Editor Studio in the Garage
# Development Build, GPL-3.0; the game's own part data), one word per value (the one most cars list). NOT TESTED ON A PS5:
# The +1 cm spacing words are the plain ones: 3356e64f, 28204ed3 and 66b2cf93 also say +1 cm but push the wheel out 5 to 8 cm.
FIT = {
    'wheel_camber': {0x08d6215a: -0.3, 0xe84dcf32: -0.27, 0xf6936bbd: -0.24, 0x1bd4b63f: -0.21, 0x2fd3de3d: -0.18, 0x3e057aa0: -0.15, 0x434f8534: -0.12, 0x50da2049: -0.09, 0x64d74843: -0.06, 0x8b0e94b1: -0.03, 0x5d56f63c: 0.02, 0x9b50ce8f: 0.03, 0x90295be0: 0.045, 0xae01f3f1: 0.06, 0xa16cdac3: 0.09, 0xb0b2794e: 0.12, 0x42dd1da9: 0.15, 0x541e402b: 0.18, 0x68116811: 0.21, 0xfa4a0c84: 0.24, 0x0d943318: 0.27, 0x73459da6: 0.3},
    'wheel_camber_front': {0xb829f506: -0.3, 0xeb3d5e74: -0.27, 0x35eaf3ce: -0.24, 0xc7a8974b: -0.21, 0x127f2cf7: -0.18, 0x24c45181: -0.15, 0x6ecc6590: -0.12, 0x01058a04: -0.09, 0x4bba9f6d: -0.06, 0x5debc3cf: -0.03, 0x75dacca4: 0.03, 0x851d6b29: 0.06, 0x620424fb: 0.09, 0x6fc5c07e: 0.12, 0x46506d94: 0.15, 0x54070901: 0.18, 0x180a9109: 0.21, 0x36cbce8b: 0.24, 0xfd68dbbe: 0.27, 0xfeb45f7d: 0.3},
    'wheel_camber_rear': {0xfb3bf280: -0.3, 0x579a8b2c: -0.27, 0x866468bf: -0.24, 0x74ee45d3: -0.21, 0x22de21b4: -0.18, 0xa1821efa: -0.15, 0xce8df911: -0.12, 0xbdabd74d: -0.09, 0x6bf1b3da: -0.06, 0xe5a62741: -0.03, 0xb7a12501: 0.03, 0xa526000b: 0.06, 0xf4d79f61: 0.09, 0x231a7be6: 0.12, 0x7abaab35: 0.15, 0x707e96bd: 0.18, 0xd63de23a: 0.21, 0xc9fac9b4: 0.24, 0xa1b3f91b: 0.27, 0xeeb51448: 0.3},
    'wheel_spacing': {0xada63d72: -0.04, 0xb3f24a0a: -0.03, 0xdcb69b82: -0.02, 0x1f6b20f2: -0.01, 0x1c80385e: 0.01, 0xf7fdef5a: 0.02, 0x01a0029e: 0.03, 0xe75b4e15: 0.04, 0xbaba74d4: 0.05, 0xbcc77232: 0.06, 0x69694b77: 0.07, 0x670046a1: 0.08, 0x12731d88: 0.09, 0x38376910: 0.1},
    'wheel_spacing_front': {0x72d4838b: -0.04, 0x937144c4: -0.03, 0x4ecb3b89: -0.02, 0x526ec2d0: -0.01, 0x70895fa8: 0.01, 0x4b6c956f: 0.02, 0x59753180: 0.03, 0xb61c6acd: 0.04, 0x92b0a3f6: 0.05, 0x20bf3f39: 0.06, 0xfc3b7632: 0.07, 0x21adc11a: 0.08, 0x1d243807: 0.09, 0x6b67548c: 0.1},
    'wheel_spacing_rear': {0xaddf454e: -0.04, 0x91908cb1: -0.03, 0x67363815: -0.02, 0x8344f032: -0.01, 0x991c3465: 0.01, 0x76af6f8c: 0.02, 0x1fcbc1c6: 0.03, 0x3923f472: 0.04, 0x14d62bd7: 0.05, 0x99f5309b: 0.06, 0xbe0df8cc: 0.07, 0xc4de8661: 0.08, 0xe27dc19f: 0.09, 0x8be91477: 0.1},
    'wheel_rim_offset': {0xbc9a8c9d: -0.06, 0xc684a071: -0.04, 0x612f55c4: -0.02, 0xda67d6f3: 0.02, 0xe8b5738e: 0.04, 0xfe8a9f38: 0.06},
    'wheel_rim_offset_front': {0x60344c7b: -0.06, 0x72c17195: -0.04, 0x0c8e2530: -0.02, 0x68e24b1f: 0.02, 0xfb5eefe2: 0.04, 0xe9124b49: 0.06},
    'wheel_rim_offset_rear': {0x8b56ceef: -0.06, 0x7583a349: -0.04, 0x67c907d4: -0.02, 0x82766768: 0.02, 0x6b3f38fa: 0.04, 0x3d7c5d6d: 0.06},
    'wheel_width': {0x235d0ae3: -0.18, 0x32a1a998: -0.15, 0x24700d35: -0.12, 0x4e2760a3: -0.09, 0x8439f67b: -0.06, 0x92eb93de: -0.05, 0x497f8107: -0.04, 0x7646da95: -0.03, 0xbb23644d: -0.02, 0xc9a30148: -0.01, 0x4749fb02: 0.01, 0x554616f6: 0.02, 0x8436fb70: 0.03, 0x544b1504: 0.04, 0x61f4b057: 0.05, 0x71a9cfc1: 0.06, 0x088a841d: 0.09, 0x2646bf95: 0.12, 0x2d5d4dc2: 0.15, 0x3b22e94d: 0.18},
    'wheel_width_front': {0x570a8d17: -0.18, 0x3b115525: -0.15, 0x2de83ad3: -0.12, 0x1fad9e5e: -0.09, 0x02416386: -0.06, 0x8521f1dd: -0.05, 0x1b001d9b: -0.04, 0x989c98d2: -0.03, 0xae52c43e: -0.02, 0xbd656263: -0.01, 0x0fa377d3: 0.01, 0xfd78d37e: 0.02, 0x764949cd: 0.03, 0xe28c1da5: 0.04, 0x509d79be: 0.05, 0x58bc89f8: 0.06, 0xfe04593d: 0.09, 0x4002785e: 0.12, 0x0e971588: 0.15, 0x1c65b125: 0.18},
    'wheel_width_rear': {0x5e072e30: -0.18, 0x2c834b45: -0.15, 0x3b43e8c6: -0.12, 0x08898352: -0.09, 0xec3a87b4: -0.06, 0xf9cd22d9: -0.05, 0xcebdccbb: -0.04, 0xde4b6bd6: -0.03, 0xf3359592: -0.02, 0x010c313f: -0.01, 0xa2d7cb56: 0.01, 0x579434d0: 0.02, 0x1b70dccf: 0.03, 0x8f68a47c: 0.04, 0x7d8c00c3: 0.05, 0xb3de6d67: 0.06, 0xdeefe3ce: 0.09, 0x4dec0388: 0.12, 0xb7c8573b: 0.15, 0xc5d6f358: 0.18},
    'wheel_size': {0x0ae70785: -0.1, 0x622f3508: -0.0875, 0x57599f5d: -0.075, 0x4548fb38: -0.0625, 0x2a16c4d4: -0.05, 0x17dd2061: -0.0375, 0x0e320d0b: -0.025, 0xf2f0d689: -0.0125, 0x81b0f228: 0.0125, 0x5da0aa08: 0.025, 0x4b9685f4: 0.0375, 0x391fe107: 0.05, 0x36e8dc99: 0.0625, 0x0f980df8: 0.075, 0xfd5c697d: 0.0875, 0xeac5444f: 0.1, 0xdc82a7ca: 0.1125, 0x92c71104: 0.125, 0xa46cb44f: 0.1375, 0x80976c8d: 0.15, 0x6e51c802: 0.1625, 0x16101780: 0.175, 0x43f5f34b: 0.1875},
    'wheel_size_front': {0xf7fdb370: -0.1, 0x0b17d9a4: -0.0875, 0x1c4b7c0b: -0.075, 0xd4f76d60: -0.0625, 0x9ee4013a: -0.05, 0xea2817c1: -0.0375, 0xc357ca21: -0.025, 0x9c05fb7e: -0.0125, 0x9fa815a7: 0.0125, 0xa9e12a19: 0.025, 0x042b5ea8: 0.0375, 0x0e717334: 0.05, 0x727f3b56: 0.0625, 0x80e5d823: 0.075, 0xbbc44ddf: 0.0875, 0xc57e6153: 0.1, 0xecde3032: 0.1125, 0x9696849c: 0.125, 0x7748c5fd: 0.1375, 0x6597229a: 0.15, 0x5bcd0f06: 0.1625, 0xca056b75: 0.175, 0x3e2153ab: 0.1875},
    'wheel_size_rear': {0x44fa5860: -0.1, 0x4f62ed3d: -0.0875, 0x3dac49d0: -0.075, 0x6adda432: -0.0625, 0x593400df: -0.05, 0xa6269ab7: -0.0375, 0x7cb747e5: -0.025, 0xc188d17b: -0.0125, 0x0089a21f: 0.0125, 0x12cf46aa: 0.025, 0x91fbc50d: 0.0375, 0xa6b5ee81: 0.05, 0xb5988c46: 0.0625, 0xd857d1c4: 0.075, 0x7acc96a3: 0.0875, 0x8c12b92f: 0.1, 0x9f375f78: 0.1125, 0x4c70bb58: 0.125, 0x116d453e: 0.1375, 0x3f932189: 0.15, 0x34f90c55: 0.1625, 0x632de8be: 0.175, 0xe4656b37: 0.1875},
}
LABELS = {'wheel_camber': 'Camber', 'wheel_camber_front': 'Front camber', 'wheel_camber_rear': 'Rear camber',
          'wheel_spacing': 'Track width', 'wheel_spacing_front': 'Front track width', 'wheel_spacing_rear': 'Rear track width',
          'wheel_rim_offset': 'Rim offset', 'wheel_rim_offset_front': 'Front rim offset', 'wheel_rim_offset_rear': 'Rear rim offset',
          'wheel_width': 'Tire width', 'wheel_width_front': 'Front tire width', 'wheel_width_rear': 'Rear tire width',
          'wheel_size': 'Tire profile', 'wheel_size_front': 'Front tire profile', 'wheel_size_rear': 'Rear tire profile'}
VALUE = {w: v for d in FIT.values() for w, v in d.items()}


def name(slot, v):
    if 'offset' in slot:
        return 'Rim offset %+d cm' % round(-v * 100)   # the game's plus tucks the spokes in; on the car and in this app + is out
    if 'camber' in slot:
        return 'Camber %+.1f°' % (-v * 180 / 3.141592653589793)
    if 'width' in slot:
        return 'Tire width %+.1f cm' % (v * 100)
    if 'size' in slot:
        return 'Profile %+.1f cm' % (v * 100)
    return 'Track %+d cm' % round(v * 100) if abs(v * 100 - round(v * 100)) < 0.05 else 'Track %+.1f cm' % (v * 100)
