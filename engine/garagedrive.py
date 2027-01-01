# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
# From the Garage Development Build (GarageEditor 1.69.1-dev.1), a fork of Save Garage; added to DB Stance Lab 27 Dec 2026.
"""DRIVETRAIN: which wheels a parked car drives, and how much of it goes to the front (EXPERIMENTAL).

It is not a part. The u32 at offset 20 of a vehicle record, after the spec at 16, names the game handling the car uses: normally
its own, whose id is the model's hash. A split is therefore one of the game's complete handling sets: weight, engine, gearing,
grip and brakes of that set come with it. Looks and parts stay. The game has 7 bands of splits; a car is offered the closest set
in each, and a poor match only where it would have no rear-, all- or front-wheel drive at all. The Garage Development Build tested one car (a Sugoi on its rally version's
set) on a PC and a PS5. Nothing else is tested, an Xbox included.

SETS: {handling: (base model, its own name or None, then FIELDS)}: share, brakes and grip to the front in thousandths, mass kg,
torque Nm, top speed km/h, final drive x100, drag x10^6, balance height and front suspension limits and raise in mm.
"""
import math

import garagedata as gd

FIELDS = ('share', 'mass', 'torque', 'top', 'final', 'drag', 'height', 'up', 'low', 'raise', 'brakes', 'grip')
# the body a set is made for: a low car never gets a van's or a truck's, nor the other way round
BODY = {'Sedans': 'car', 'Muscle Cars': 'car', 'Coupes': 'car', 'Sports': 'car', 'Supercars': 'car', 'SUVs': 'tall',
        'Pickups': 'tall', 'Vans': 'tall', 'Off-Road Vehicles': 'tall'}
ELECTRIC = frozenset({'neon', 'raiden', 'vivanite'})      # these only swap among themselves
# the steps offered, by the share of the drive that goes to the front: rear-wheel drive, five of all-wheel drive (one more
# for the electric cars) and front-wheel drive. Each step is the closest set the game has in its band
BANDS = ((0, 0), (100, 100), (150, 150), (200, 200), (220, 240), (300, 330), (350, 370), (400, 425), (450, 480), (500, 500), (700, 700), (1000, 1000))
LIMIT = 1.2                     # a set further than this from the car's own is a poor match (distance below): see choices()
SETS = {
    0x8777ee43: ('akane', None, 1000, 1295, 230, 228, 360, 550, 0, 125, -135, 10, 630, 500),
    0xfdaebf27: ('aleutian', None, 500, 2550, 450, 230, 360, 440, 310, 150, -165, 10, 610, 484),
    0xe8ee6ce3: ('allander', None, 500, 1650, 250, 230, 380, 580, 245, 155, -165, 10, 610, 490),
    0xb98738f8: ('animus', None, 400, 1970, 400, 242, 350, 530, 230, 120, -130, 10, 550, 494),
    0x32f45821: ('arcturus', None, 0, 1700, 350, 215, 350, 550, 145, 155, -145, 0, 576, 494),
    0xd3d366b1: ('asterope2', None, 1000, 1350, 245, 205, 350, 550, 240, 155, -155, 0, 620, 488),
    0x258c9364: ('astron', None, 300, 1920, 480, 269, 300, 630, 220, 145, -175, 20, 625, 494),
    0x08852855: ('baller2', None, 500, 1800, 420, 230, 380, 540, -45, 165, -160, 10, 580, 492),
    0xcc8a305c: ('baller8', None, 500, 2615, 560, 233, 360, 510, 200, 150, -165, 10, 560, 488),
    0x0b6cd7a4: ('bandito', None, 0, 960, 365, 168, 350, 670, 50, 155, -130, 0, 495, 489),
    0xc1e908d2: ('banshee', None, 0, 1565, 484, 268, 350, 510, 75, 105, -145, 15, 580, 500),
    0x44546439: ('bfinjection4', None, 0, 930, 370, 212, 400, 650, 108, 175, -180, 0, 580, 480),
    0xfefd644f: ('bison', None, 400, 2130, 400, 201, 350, 570, 210, 160, -150, 0, 545, 488),
    0x17b17bf8: ('bison1800', None, 450, 2235, 415, 190, 350, 600, 105, 150, -150, 0, 565, 492),
    0x50a8bee2: ('bison3800', None, 300, 2980, 920, 178, 320, 540, -130, 150, -170, 0, 520, 488),
    0xab092c04: ('bison900', None, 500, 1980, 385, 201, 350, 520, 90, 155, -145, 0, 575, 490),
    0x194c4397: ('blast', None, 300, 760, 185, 117, 400, 500, 20, 180, -140, 0, 500, 508),
    0x3dee5eda: ('blista2', None, 1000, 920, 170, 215, 375, 590, 115, 150, -170, 30, 610, 498),
    0x3fc5d440: ('bobcatxl', None, 425, 1800, 345, 202, 345, 570, 140, 165, -160, 0, 525, 491),
    0xff2cd77b: ('bogan', None, 1000, 1450, 240, 196, 350, 450, -80, 140, -145, 0, 585, 491),
    0x898eccea: ('boxville', None, 0, 3850, 750, 175, 355, 800, 460, 160, -180, 20, 575, 457),
    0xd756460c: ('buccaneer', None, 0, 1910, 445, 205, 400, 540, 270, 190, -160, 0, 615, 503),
    0xedd516c6: ('buffalo', None, 0, 1880, 426, 227, 350, 420, 89, 140, -165, 10, 640, 502),
    0x36f2d2cf: ('buffalo6', None, 0, 2000, 535, 257, 320, 560, 185, 135, -150, 0, 593, 488),
    0xafbb2ca4: ('burrito', None, 0, 2350, 365, 192, 395, 550, 160, 140, -170, 0, 560, 472),
    0xf3a5f200: ('caracara4x4', None, 330, 2340, 405, 210, 350, 580, -220, 190, -150, 0, 525, 484),
    0x7b8ab45f: ('carbonizzare', None, 0, 1540, 480, 265, 400, 550, 85, 145, -145, 0, 640, 484),
    0xc29f8f4e: ('cavalcade3', None, 350, 2830, 590, 274, 380, 610, 240, 155, -160, 10, 520, 480),
    0x16186345: ('chavosxs', None, 1000, 1530, 328, 262, 480, 470, 60, 135, -145, 10, 620, 492),
    0x0d4e5f4d: ('cheetah2', None, 0, 1630, 380, 281, 350, 360, 20, 100, -120, 0, 610, 490),
    0x14d69010: ('chino', None, 0, 2400, 580, 218, 350, 550, 180, 150, -140, 0, 550, 500),
    0x440851d8: ('comet7', None, 0, 1700, 705, 311, 350, 490, 140, 140, -140, 0, 610, 474),
    0xc189e231: ('cometretro', None, 0, 1340, 430, 247, 320, 570, 260, 100, -130, 0, 572, 496),
    0x28b67aca: ('contender', None, 370, 2850, 670, 230, 350, 590, -260, 155, -150, 0, 550, 498),
    0x067bc037: ('coquette', None, 0, 1500, 459, 268, 350, 550, 220, 110, -135, 0, 605, 485),
    0x3c4e2113: ('coquette2', None, 0, 1410, 560, 252, 375, 580, 260, 60, -160, 35, 525, 486),
    0x98f65a5e: ('coquette4', None, 0, 1600, 585, 301, 350, 500, 220, 120, -130, 0, 590, 486),
    0xcf37bcc3: ('crawler', None, 300, 1350, 209, 154, 350, 540, 430, 150, -165, 0, 540, 494),
    0x68a5d1ef: ('cypher', None, 0, 1550, 485, 263, 300, 600, 225, 130, -145, 0, 585, 478),
    0x0443b4f4: ('declasse500', None, 0, 1640, 225, 160, 345, 450, 0, 165, -160, 0, 550, 470),
    0xfa9d4065: ('devanity', None, 0, 2220, 535, 215, 350, 520, 160, 140, -150, 0, 489, 486),
    0x4c3fff49: ('deviant', None, 0, 1550, 485, 229, 350, 550, 181, 140, -165, 20, 568, 494),
    0x04ce68ac: ('dominator', None, 0, 1580, 435, 242, 300, 530, 420, 145, -150, 0, 594, 498),
    0x196f9418: ('dominator7', None, 0, 1625, 435, 263, 380, 560, 150, 140, -145, 10, 570, 488),
    0xe5b3aca1: ('dominator9', None, 0, 1820, 555, 253, 400, 560, 230, 140, -152, 0, 600, 490),
    0xfe6d9e0b: ('dominatorbuggy', None, 0, 1300, 435, 212, 350, 580, 175, 155, -175, 40, 560, 486),
    0xe2234987: ('dominatorclassic', None, 0, 1400, 402, 227, 350, 570, 380, 150, -150, 5, 610, 496),
    0xd2389392: ('dorado', None, 400, 2150, 458, 193, 350, 530, 230, 160, -170, 0, 555, 492),
    0x28eab80f: ('drafter', None, 225, 1800, 500, 256, 350, 610, 80, 120, -130, 5, 595, 492),
    0x462fe277: ('dubsta', None, 320, 2600, 510, 236, 350, 560, 365, 160, -175, 0, 540, 499),
    0x0bba2261: ('elegy', None, 100, 1430, 345, 246, 385, 580, 220, 125, -180, 20, 575, 507),
    0x4ee74355: ('emerus', None, 0, 1374, 551, 323, 400, 590, 160, 110, -130, 0, 630, 466),
    0xd7278283: ('emperor', None, 0, 1775, 267, 172, 300, 400, 240, 140, -175, 20, 540, 486),
    0x3a196cea: ('feroci', None, 0, 1680, 431, 216, 350, 500, 150, 150, -150, 0, 605, 485),
    0xe43c11e5: ('fr36', None, 0, 1520, 328, 228, 350, 550, 110, 145, -150, 10, 585, 498),
    0x3944d5a0: ('furia', None, 0, 1465, 567, 314, 350, 580, 155, 90, -125, 0, 590, 482),
    0x7836ce2f: ('futo', None, 0, 1000, 147, 211, 350, 490, 110, 105, -160, 20, 568, 499),
    0xcb84df29: ('ganado', None, 0, 1490, 474, 212, 350, 610, 225, 150, -160, 0, 540, 497),
    0x734c5e50: ('gauntlet4', None, 0, 1945, 900, 314, 400, 540, 235, 140, -155, 0, 600, 483),
    0x817afaad: ('gauntlet5', None, 0, 1540, 457, 245, 350, 510, 350, 150, -170, 0, 560, 503),
    0x9628879c: ('granger', None, 350, 2345, 340, 248, 350, 600, 175, 160, -130, 0, 520, 488),
    0x1677cbb9: ('granger3600lx', None, 400, 2455, 385, 248, 350, 550, 430, 165, -130, 0, 530, 488),
    0xd7c7b446: ('gresleyxt', None, 410, 2500, 465, 231, 380, 610, 110, 150, -140, 10, 530, 498),
    0xedb3aebd: ('greta', None, 1000, 1390, 368, 221, 360, 500, 60, 148, -145, 10, 600, 478),
    0x7eaac5f4: ('grouse', None, 1000, 1320, 245, 195, 250, 560, 85, 140, -170, 0, 585, 488),
    0x4dc079d7: ('growler', None, 0, 1420, 282, 233, 365, 620, 205, 100, -120, 0, 635, 486),
    0xea6a047f: ('hellion', None, 500, 1980, 340, 189, 350, 500, 285, 175, -160, 0, 575, 488),
    0x00e83c17: ('hermes', None, 0, 1900, 535, 231, 350, 580, 180, 65, -170, 0, 505, 474),
    0x23ca25f2: ('hustler', None, 0, 1100, 185, 163, 350, 460, 320, 100, -140, 0, 535, 480),
    0xe3788bb1: ('impaler5', None, 0, 1840, 435, 233, 350, 520, 275, 140, -170, 30, 540, 488),
    0xf55d2f7a: ('impaler6', None, 0, 1640, 400, 202, 300, 500, 155, 145, -135, 0, 540, 492),
    0xac33179c: ('infernus2', None, 0, 1575, 530, 308, 350, 540, 0, 75, -120, 0, 615, 476),
    0x34dd8aa1: ('intruder', None, 0, 1885, 453, 258, 350, 510, 130, 155, -140, 0, 615, 485),
    0xbb78956a: ('italirsx', None, 150, 1770, 645, 306, 350, 590, 135, 130, -135, 0, 600, 494),
    0xf8d48e7a: ('journey', None, 0, 4000, 640, 165, 355, 420, 515, 160, -150, 0, 490, 463),
    0x1b8165d3: ('jubilee', None, 350, 2660, 748, 237, 350, 550, 135, 150, -180, 25, 530, 490),
    0xf38c4245: ('jugular', None, 150, 1745, 551, 262, 370, 580, 156, 120, -145, 10, 600, 503),
    0xf8c2e0e7: ('kamacho', None, 500, 3000, 475, 211, 350, 590, 340, 180, -170, 10, 540, 477),
    0xce0b9f22: ('landstalker2', None, 500, 2720, 560, 238, 350, 550, 110, 170, -150, 0, 545, 488),
    0x2a083060: ('lasso', None, 1000, 1530, 327, 212, 350, 440, 240, 140, -155, 15, 630, 488),
    0x57a536c6: ('lowline', None, 300, 1980, 390, 231, 350, 540, 65, 135, -145, 10, 568, 494),
    0x63171d46: ('mambagt', None, 0, 1050, 550, 282, 350, 530, 140, 120, -140, 0, 594, 478),
    0x81634188: ('manana', None, 0, 1980, 417, 186, 350, 500, 200, 130, -110, 10, 530, 474),
    0x49863e9c: ('marshall', None, 500, 5000, 1450, 167, 355, 580, 360, 370, -300, 0, 480, 443),
    0x8a6354b8: ('meritlx', None, 1000, 1715, 313, 239, 350, 550, 120, 140, -145, 20, 595, 476),
    0x36848602: ('mesa', None, 300, 1680, 408, 214, 350, 550, 340, 165, -170, 0, 570, 485),
    0xed7eada4: ('minivan', None, 1000, 2050, 344, 221, 350, 510, 125, 160, -130, 0, 595, 471),
    0xe1b7c320: ('montagne', None, 450, 2100, 321, 212, 340, 560, 15, 150, -175, 0, 500, 486),
    0x4e393796: ('montagnepu', None, 400, 2205, 330, 215, 350, 560, -130, 160, -150, 0, 570, 488),
    0x16c43d15: ('montagnexl', None, 500, 1900, 308, 205, 350, 510, 160, 160, -170, 0, 560, 490),
    0x3e5dc117: ('moocher', None, 0, 4535, 600, 158, 350, 430, 580, 180, -150, 0, 505, 474),
    0x91ca96ee: ('neon', None, 350, 2295, 720, 269, 350, 550, -85, 100, -140, 0, 595, 501),
    0x185e2ff3: ('outlaw', None, 330, 780, 373, 175, 400, 650, 45, 175, -150, 0, 595, 512),
    0xe550775b: ('paragon', None, 230, 2160, 655, 254, 400, 550, 180, 120, -145, 0, 595, 498),
    0x615872f5: ('parkland', None, 0, 2220, 458, 191, 350, 570, 215, 160, -170, 0, 565, 473),
    0xe9805550: ('penumbra', None, 1000, 1500, 326, 244, 380, 530, 110, 110, -150, 0, 618, 494),
    0xd3be5f0c: ('penumbraff', None, 1000, 1330, 288, 236, 350, 560, -30, 110, -150, 0, 591, 498),
    0x831a21d5: ('phoenix', None, 0, 1660, 453, 216, 350, 490, 210, 100, -155, 20, 540, 503),
    0x59e0fbf3: ('picador', None, 0, 1740, 420, 230, 300, 500, -10, 130, -190, 30, 555, 485),
    0x20fe4623: ('pmp700', None, 0, 2000, 600, 249, 350, 520, 0, 140, -145, 0, 665, 488),
    0xbb6b404f: ('primo', None, 1000, 1830, 302, 195, 300, 560, 125, 150, -170, 15, 625, 498),
    0xa4d99b7d: ('raiden', None, 300, 2100, 600, 255, 350, 550, -75, 140, -155, 20, 610, 498),
    0x52db01e0: ('rancher', None, 500, 2015, 373, 174, 360, 520, 230, 160, -175, 0, 545, 494),
    0xb802dd46: ('rebel', None, 480, 1580, 280, 186, 350, 550, 215, 180, -160, 0, 585, 496),
    0xd77e5276: ('reblagts', None, 410, 2360, 465, 231, 380, 550, 375, 150, -140, 10, 565, 494),
    0x39dd8bb8: ('reclaimer', None, 400, 2025, 420, 202, 380, 620, -70, 160, -150, 0, 553, 482),
    0xb9ab1496: ('reclaimerclassic', None, 300, 2730, 357, 207, 285, 540, 370, 140, -155, 10, 585, 468),
    0xa4a4e453: ('riata', None, 300, 2030, 460, 219, 350, 550, 225, 215, -180, 0, 600, 494),
    0x457926d1: ('riataclassic', None, 500, 1450, 232, 154, 350, 480, 430, 150, -160, 0, 535, 481),
    0xf26ceff9: ('ruiner', None, 0, 1415, 353, 219, 350, 460, -75, 145, -140, 0, 584, 488),
    0x4543b74d: ('rumpo', None, 0, 2350, 365, 192, 395, 620, 330, 190, -200, 0, 498, 473),
    0xddc0337e: ('sandking_4dr', None, 400, 3700, 985, 214, 380, 560, 130, 190, -180, 0, 565, 488),
    0x5255a737: ('sandkingxt', None, 330, 3855, 1025, 214, 380, 580, 35, 190, -170, 0, 565, 467),
    0xa774b5a6: ('schafter3', None, 0, 2250, 646, 277, 350, 560, 100, 145, -155, 0, 575, 489),
    0xcff986eb: ('schafters', None, 0, 1575, 305, 273, 350, 520, 105, 145, -145, 10, 545, 486),
    0x34cfa6fa: ('schutzen', None, 0, 2250, 747, 284, 350, 520, 70, 85, -160, 20, 550, 493),
    0x742430a2: ('schutzen', 'Schutzen, all-wheel version', 350, 2250, 747, 479, 350, 520, 70, 85, -160, 20, 550, 650),
    0xfc878c91: ('sentinelclassic2', None, 0, 1300, 230, 228, 400, 480, 175, 135, -140, 0, 560, 498),
    0xae679517: ('shifter', None, 0, 2350, 395, 192, 350, 550, 225, 190, -180, 0, 564, 478),
    0x875550ce: ('shuttle', None, 350, 2350, 380, 215, 350, 550, 480, 170, -145, 0, 558, 468),
    0x2b7f9de3: ('slamvan', None, 0, 3030, 485, 164, 345, 520, 190, 155, -160, 0, 540, 462),
    0xcfb3870c: ('speedo', None, 0, 2350, 365, 192, 395, 550, 160, 150, -160, 0, 465, 480),
    0x5f1cde43: ('spritz', None, 330, 3450, 328, 181, 395, 550, 390, 150, -160, 0, 545, 438),
    0xa6a7128a: ('stallion', None, 0, 1560, 535, 233, 350, 590, 230, 150, -150, 0, 575, 487),
    0xa7ede74d: ('stanier', None, 0, 1825, 385, 236, 350, 470, 25, 120, -165, 30, 545, 486),
    0x2bd3b846: ('stanier55', None, 0, 1530, 321, 183, 340, 530, 390, 145, -115, 0, 560, 489),
    0x33f2dea5: ('stanierg2', None, 0, 1875, 402, 225, 350, 500, 20, 120, -180, 40, 535, 492),
    0x3adb9758: ('sugoi', None, 1000, 1300, 268, 233, 350, 600, 225, 140, -140, 10, 615, 500),
    0x5b653ef6: ('sugoi', 'Sugoi, rally version', 500, 1000, 268, 233, 350, 550, 0, 140, -140, 10, 626, 482),
    0x39da2754: ('sultan', None, 240, 1360, 301, 205, 350, 600, 165, 135, -155, 20, 625, 503),
    0xcc891feb: ('sungrazer', None, 0, 1200, 256, 193, 340, 530, 160, 145, -130, 0, 505, 474),
    0x12516aec: ('swamp', None, 350, 5000, 540, 107, 325, 900, 380, 420, -320, 0, 480, 468),
    0xb5d306a4: ('tailgater2', None, 400, 1525, 346, 223, 360, 530, 180, 135, -145, 10, 580, 498),
    0x1044926f: ('tempesta', None, 200, 1575, 470, 275, 330, 520, 170, 120, -135, 0, 620, 494),
    0x3e3d1f59: ('thrax', None, 200, 1960, 970, 325, 300, 510, 150, 125, -145, 10, 618, 496),
    0xba5334ac: ('toros', None, 320, 2200, 665, 252, 380, 590, 250, 140, -130, 0, 540, 494),
    0x59b35f0c: ('transgressor', None, 0, 1700, 515, 216, 350, 550, 280, 185, -155, 0, 560, 500),
    0x11598105: ('trotter', None, 0, 6500, 900, 150, 350, 550, 0, 140, -180, 40, 505, 455),
    0x56d42971: ('tulip', None, 0, 1700, 563, 221, 350, 550, 250, 185, -135, 0, 550, 494),
    0x1004eda4: ('tulip2', None, 0, 1425, 325, 202, 350, 550, 185, 135, -105, 0, 530, 494),
    0xfd128dfd: ('vamos', None, 0, 1560, 385, 205, 350, 460, 100, 170, -120, 0, 575, 499),
    0xa42fc3a5: ('vectre', None, 0, 1830, 410, 297, 350, 540, 260, 130, -130, 5, 580, 486),
    0x1635c007: ('vigero3', None, 0, 1790, 597, 286, 400, 520, 185, 140, -150, 0, 588, 493),
    0x78529595: ('vitello', None, 220, 1575, 548, 296, 400, 500, 90, 110, -115, 0, 598, 486),
    0xae2cc02a: ('vivanite', None, 700, 2180, 312, 247, 200, 540, 200, 170, -150, 10, 535, 480),
    0x56cdee7d: ('vstr', None, 0, 1880, 727, 295, 340, 560, 90, 140, -150, 0, 625, 486),
    0x62d848c4: ('walton', None, 0, 1455, 275, 203, 350, 460, 315, 155, -140, 25, 535, 484),
    0x8e08ec82: ('wastelander', None, 400, 5850, 1540, 178, 355, 550, 540, 255, -200, 0, 545, 494),
    0x737daec2: ('willard', None, 1000, 1700, 368, 230, 385, 570, -55, 140, -160, 20, 635, 482),
    0x88790415: ('willard', 'Transient, all-wheel version', 500, 1700, 368, 230, 385, 570, -55, 140, -160, 20, 635, 482),
    0x8cf5cae1: ('windsor2', None, 0, 2380, 781, 280, 400, 570, 240, 120, -145, 10, 590, 484),
    0xdcbe2e3f: ('woodland', None, 1000, 1240, 208, 184, 350, 480, 140, 150, -160, 0, 585, 485),
    0x070da056: ('wymankitcar', None, 0, 910, 360, 256, 420, 560, 80, 105, -135, 20, 520, 486),
    0x47bbcf2e: ('xls', None, 450, 1955, 380, 239, 380, 560, -50, 162, -150, 0, 540, 488),
    0x6f946279: ('yosemite', None, 0, 2000, 370, 187, 350, 550, 230, 130, -125, 0, 584, 472),
    0x8ef5e388: ('yosemite1500', None, 300, 2050, 356, 199, 300, 530, 245, 160, -160, 0, 580, 496),
    0x3d29cd2b: ('youga2', None, 0, 2150, 324, 175, 395, 490, -30, 165, -170, 0, 560, 488),
    0x1779bdf3: ('yougaxl', None, 0, 2160, 340, 193, 365, 520, 360, 165, -150, 0, 560, 466),
    0xb8e2ae18: ('zion2', None, 0, 1710, 302, 233, 400, 510, 165, 120, -150, 15, 592, 489),
    0xd757d97d: ('zorrusso', None, 200, 1600, 470, 274, 330, 530, 0, 120, -135, 0, 575, 489),
}
CLASS = {m[0]: m[4] for m in gd.MODELS if m[0]}


def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) & 0xffffffff
        h = (h + (h << 10)) & 0xffffffff
        h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff
    h ^= h >> 11
    return (h + (h << 15)) & 0xffffffff


def info(word):
    """A set's numbers by name (FIELDS), with its base model's name and its own."""
    x = SETS[word]
    return dict(zip(FIELDS, x[2:]), base=x[0], name=x[1])


OWN = {h: info(h) for h, x in SETS.items() if x[1] is None}         # a model's own set has the model's hash
MODEL_OF_BASE = {x['base']: mh for mh, x in OWN.items()}
SPEC_MODEL = {joaat(x['base'] + '_base_spec'): mh for mh, x in OWN.items()}


def model_of(spec, word):
    """A record's model from its spec and the word after it. That word is the model's hash, except on a car put on another
    set, where the spec says which car it is."""
    mh = SPEC_MODEL.get(spec)
    return mh if mh is not None and word in SETS else word


def distance(a, b):
    """How far set b is from a car whose own is a (info() of each): 0 the same, about 0.5 a similar car, over 1 another kind
    of car. Weight, torque, top speed, gearing, drag, balance and suspension; a version of the same car is preferred."""
    def far(k):
        return abs(math.log(a[k] / b[k]))
    d = (far('mass') + far('torque') / 1.5 + 2 * far('top') + far('final') / 2 + 0.3 * far('drag')
         + abs(a['height'] - b['height']) / 1000 + 2 * sum(abs(a[k] - b[k]) for k in ('up', 'low', 'raise')) / 1000)
    if CLASS.get(a['base']) != CLASS.get(b['base']):
        d += 0.05
    if b['name'] and a['base'] == b['base']:
        d -= 0.3
    return max(0.0, d)


def fits(mh, word):
    """Whether a set may go on a model at all: another road car's (or a version of its own), for the same kind of body
    and the same fuel."""
    if mh not in OWN or word not in SETS or word == mh:
        return False
    a, b = OWN[mh]['base'], SETS[word][0]
    return BODY.get(CLASS.get(a)) == BODY.get(CLASS.get(b)) and (a in ELECTRIC) == (b in ELECTRIC)


def choices(mh):
    """The sets offered for a model, the drive going from the rear to the front: for each band of BANDS but the one of its
    own drive the closest set, when it is within LIMIT. LOCAL (DB Stance Lab, owner 1 Jan 2027): a car left without rear-,
    all- or front-wheel drive that way still gets the closest set there is for it; poor() names those."""
    if mh not in OWN:
        return []
    own, out, far = OWN[mh], [], {}
    for lo, hi in BANDS:
        if lo <= own['share'] <= hi:
            continue
        near = min(((distance(own, info(w)), w) for w, x in SETS.items() if lo <= x[2] <= hi and fits(mh, w)), default=None)
        if near and near[0] <= LIMIT:
            out.append(near[1])
        elif near:
            k = kind(SETS[near[1]][2])
            far[k] = min(far.get(k, near), near)
    have = {kind(own['share'])} | {kind(SETS[w][2]) for w in out}
    return sorted(out + [w for k, (_d, w) in far.items() if k not in have], key=lambda w: SETS[w][2])


def kind(share):
    return 'RWD' if share == 0 else 'FWD' if share == 1000 else 'AWD'


def poor(mh):
    """Those of choices() that are another kind of car: offered with a warning."""
    return [w for w in choices(mh) if distance(OWN[mh], info(w)) > LIMIT]


def say(word):
    """A set's drive in words, for the log."""
    share = SETS[word][2]
    return 'rear-wheel drive' if share == 0 else 'front-wheel drive' if share == 1000 else \
        'all-wheel drive, %s%% front' % ('%.1f' % (share / 10)).replace('.0', '')


# LOCAL (DB Stance Lab): the words the Tuning tab shows
def split(word):
    share = SETS[word][2]
    return 'RWD' if share == 0 else 'FWD' if share == 1000 else 'AWD %g%% front' % (share / 10)


def numbers(word):
    x = info(word)
    return '{:,} kg, {:,} Nm, {} km/h'.format(x['mass'], x['torque'], x['top'])
