"""Hi-vis colour check (detection/hivis.py) on made-up pictures."""
import numpy as np
from detection.hivis import check_vests

BOX = [100, 100, 160, 180]


def picture(vest_bgr, scene=(120, 120, 120)):
    img = np.full((360, 640, 3), scene, np.uint8)
    img[100:180, 100:160] = vest_bgr
    return img


def judged(img):
    objs = [{'id': -1, 'cls': 'vest', 'box': BOX, 'conf': 0.5}]
    check_vests(img, objs)
    return objs[0]['cls']


def test_hivis_colours_stay_vests():
    assert judged(picture((0, 255, 210))) == 'vest'        # fluorescent yellow
    assert judged(picture((60, 200, 170))) == 'vest'       # pale lime (overcast)
    assert judged(picture((0, 110, 255))) == 'vest'        # orange


def test_white_shirt_and_dark_suit_are_no_vest():
    assert judged(picture((235, 235, 235))) == 'no vest'
    assert judged(picture((40, 30, 30))) == 'no vest'


def test_dark_scene_is_not_judged():
    assert judged(picture((235, 235, 235), scene=(20, 20, 20))) == 'vest'
