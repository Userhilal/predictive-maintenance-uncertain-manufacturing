"""Require a timestamp and a separately recorded SHA for each completed stage."""
from .sprint import BASE, authenticate, check, HASH, L
import re
import json
import numpy as np


def verified(folder, name, digest):
    path = folder/name
    check(HASH(path) == digest, 'Untrusted '+name)
    info = json.loads(path.read_bytes())
    for file, expected in info['hashes'].items():
        check(HASH(folder/file) == expected, file)
    return info


def open_run(stamp, ready):
    check(re.fullmatch('[0-9]{8}T[0-9]{12}Z', stamp), 'stamp')
    out = BASE/stamp
    refs = authenticate(out)
    info = verified(out,'ready.json',ready)
    check(info['code'] == HASH(L.Path(__file__).with_name('sprint.py')), 'S5 code')
    return (out,refs,info,*(np.load(out/(f+'.npy'),mmap_mode='r',allow_pickle=False)
                           for f in ('x','meta','pred')))
