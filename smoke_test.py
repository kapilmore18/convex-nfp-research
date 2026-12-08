"""Explicit tests only: never invoked when the UI starts."""
import argparse
from pathlib import Path
import sys
import unittest
from nfp import features


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--require-clipper2',action='store_true',help='Fail unless Clipper2 is available and tested too.')
    args=p.parse_args()
    f=features()
    print('Engine features:',f,flush=True)
    if args.require_clipper2 and not f['engines']['clipper2']:
        print('FAIL: Clipper2 is required but unavailable. Run SETUP_WINDOWS.bat.',file=sys.stderr)
        return 2
    suite=unittest.defaultTestLoader.discover(str(Path(__file__).resolve().parent/'tests'),pattern='test_*.py')
    if suite.countTestCases()==0:
        print('FAIL: no tests were discovered.',file=sys.stderr)
        return 2
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if result.skipped:
        print('\nSome optional-engine tests were skipped; this is NOT full two-engine validation.')
    return 0 if result.wasSuccessful() else 1


if __name__=='__main__':
    raise SystemExit(main())
