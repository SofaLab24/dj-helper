"""The quality check on the command line: lists the tracks whose real quality is lower than the file claims.

Usage: python src/report.py folder [--csv out.csv] [--all]

Audio files are only ever read, never modified.
"""
import argparse
import csv
import os
import sys

from check import realquality as q


def write_csv(path, rows):
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, ['verdict', 'path', 'claims', 'looks', 'cutoff', 'reason', 'stops'], extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)


def sort_key(r):
    return q.ORDER[r['verdict']], r['cutoff'], r['path'].lower()


def main():
    ap = argparse.ArgumentParser(description='Find tracks whose real quality is lower than claimed.')
    ap.add_argument('folder')
    ap.add_argument('--csv', help='save every result to this CSV file')
    ap.add_argument('--all', action='store_true', help='also print the OK files')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    rows = sorted(q.scan(q.find_audio(a.folder)), key=sort_key)
    for r in rows:
        if a.all or r['verdict'] != q.OK or r['stops']:
            cut = f"  (stops after {r['stops']:.0f} of {r['seconds']:.0f} seconds)" if r['stops'] else ''
            print(f"{r['verdict']:5}  {r['cutoff']:5.1f} kHz  {r['claims']:14} looks {r['looks']:13} {os.path.basename(r['path'])}{cut}")
    print('\n' + ', '.join(f"{sum(r['verdict'] == v for r in rows)} {v}" for v in q.ORDER))
    if a.csv:
        write_csv(a.csv, rows)


if __name__ == '__main__':
    main()
