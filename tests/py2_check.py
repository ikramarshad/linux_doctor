"""Matching checks that also run on Python 2.6 / 2.7 (Red Hat / CentOS 6 and 7).

Usage: python tests/py2_check.py
"""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, ROOT)
src = open(os.path.join(ROOT, 'tests', 'test_doctor.py')).read()
ns = {}
start = src.index('ERRORS = ['); end = src.index('class ErrorMatching')
exec(src[start:end], ns)
from linuxdoctor.knowledge import Knowledge
k = Knowledge()
bad = 0
for text, want, groups in ns['ERRORS']:
    h = k.match_errors(text)
    if not h or h[0][1]['id'] != want: bad += 1; print('ERR', text, h and h[0][1]['id'])
for text, want in ns['QUESTIONS']:
    h = k.match_recipes(text)
    if not h or h[0][1]['id'] != want: bad += 1; print('Q', text, h and h[0][1]['id'])
print('checked %d, wrong %d' % (len(ns['ERRORS']) + len(ns['QUESTIONS']), bad))
sys.exit(1 if bad else 0)
