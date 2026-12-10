#!/usr/bin/env python3
"""Reproducible legitimate-URL evaluation; no model predictions are fabricated.

Usage:
  python evaluate_legitimate.py sample --tranco tranco.csv --list-id YOUR_ID --out candidate_review.csv
  # Manually validate and set validation_status=approved, validation_evidence=...
  python evaluate_legitimate.py prepare --review candidate_review.csv --out approved_urls.csv
  # Use your *deployed* model to populate predicted_label for each URL.
  python evaluate_legitimate.py score --predictions predictions.csv --out evaluation_summary.json
"""
import argparse
import csv
import json
import random
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

SEED = 20261208
BANDS = [(1, 10000), (10001, 100000), (100001, 1000000)]


def read_csv(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fieldnames):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def sample(args):
    if not args.list_id or args.list_id == 'YOUR_ID':
        raise SystemExit('Please supply the actual permanent Tranco list identifier.')
    rng = random.Random(SEED)
    pools = {band: [] for band in BANDS}
    with open(args.tranco, newline='', encoding='utf-8-sig') as f:
        for row in csv.reader(f):
            if len(row) < 2:
                continue
            try:
                rank = int(row[0])
            except ValueError:
                continue
            domain = row[1].strip().lower().rstrip('.')
            if not domain or '/' in domain or ' ' in domain:
                continue
            for band in BANDS:
                if band[0] <= rank <= band[1]:
                    pools[band].append((rank, domain))
                    break
    rows = []
    for band in BANDS:
        pool = pools[band]
        if len(pool) < args.per_band:
            raise SystemExit(f'Ranking band {band} has only {len(pool)} entries; expected {args.per_band}.')
        for rank, domain in rng.sample(pool, args.per_band):
            rows.append({
                'url': f'https://{domain}/', 'domain': domain, 'tranco_rank': rank,
                'rank_band': f'{band[0]}-{band[1]}', 'source': 'Tranco',
                'tranco_list_id': args.list_id, 'sample_seed': SEED,
                'validation_status': 'unreviewed', 'validation_evidence': '',
                'notes': ''
            })
    rng.shuffle(rows)
    cols = ['url', 'domain', 'tranco_rank', 'rank_band', 'source', 'tranco_list_id', 'sample_seed',
            'validation_status', 'validation_evidence', 'notes']
    write_csv(args.out, rows, cols)
    print(f'Created {args.out} with {len(rows)} UNVERIFIED candidate domains; do not classify them as legitimate yet.')


def prepare(args):
    rows = read_csv(args.review)
    approved = []
    for row in rows:
        if row.get('validation_status', '').strip().lower() != 'approved':
            continue
        if not row.get('validation_evidence', '').strip():
            raise SystemExit(f'Missing validation_evidence for approved URL {row.get("url")}')
        url = row.get('url', '')
        parsed = urlparse(url)
        if parsed.scheme not in ('https', 'http') or not parsed.netloc:
            raise SystemExit(f'Invalid URL: {url}')
        row['actual_label'] = 'legitimate'
        row['predicted_label'] = ''
        row['prediction_details'] = ''
        approved.append(row)
    if not approved:
        raise SystemExit('No approved URLs with validation evidence. Review candidates first.')
    cols = list(dict.fromkeys([*rows[0].keys(), 'actual_label', 'predicted_label', 'prediction_details']))
    write_csv(args.out, approved, cols)
    print(f'Prepared {len(approved)} verified examples in {args.out}. Populate predicted_label using the DEPLOYED model, then score.')


def normalise_prediction(label):
    label = label.strip().lower()
    if label in ('phishing', 'phish', 'malicious', '1'):
        return 'phishing'
    if label in ('legitimate', 'benign', 'safe', '0'):
        return 'legitimate'
    return None


def score(args):
    rows = read_csv(args.predictions)
    if not rows:
        raise SystemExit('Predictions CSV has no records.')
    seen = set()
    counts = Counter()
    per_band = {}
    for row in rows:
        url = row.get('url', '')
        if url in seen:
            raise SystemExit(f'Duplicate URL: {url}')
        seen.add(url)
        if row.get('actual_label', '').strip().lower() != 'legitimate':
            raise SystemExit(f'Unexpected actual_label for {url}. This experiment includes legitimate URLs only.')
        if row.get('validation_status', '').strip().lower() != 'approved' or not row.get('validation_evidence', '').strip():
            raise SystemExit(f'No independent approval evidence for {url}.')
        pred = normalise_prediction(row.get('predicted_label', ''))
        if pred is None:
            counts['unscored_or_invalid'] += 1
        elif pred == 'legitimate':
            counts['TN'] += 1
        else:
            counts['FP'] += 1
        band = row.get('rank_band', 'unspecified')
        group = per_band.setdefault(band, Counter())
        group[pred or 'unscored_or_invalid'] += 1
    total = len(rows)
    valid = counts['TN'] + counts['FP']
    result = {
        'experiment': 'Independent legitimate-URL evaluation (legitimate URLs only)',
        'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'total_approved_urls': total,
        'n_scored': valid,
        'n_unscored_or_invalid': counts['unscored_or_invalid'],
        'true_negatives': counts['TN'],
        'false_positives': counts['FP'],
        'specificity': round(counts['TN'] / valid, 6) if valid else None,
        'false_positive_rate': round(counts['FP'] / valid, 6) if valid else None,
        'by_rank_band': {k: dict(v) for k, v in per_band.items()},
        'caveat': 'This test cannot calculate phishing recall, overall accuracy or balanced accuracy by itself. Unscored inputs are excluded from FPR denominator and must be disclosed.'
    }
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))
    if counts['unscored_or_invalid']:
        print('WARNING: There are unscored/invalid predictions; do not describe this as a completed evaluation.')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='command', required=True)
    s = sub.add_parser('sample')
    s.add_argument('--tranco', required=True)
    s.add_argument('--list-id', required=True)
    s.add_argument('--out', default='candidate_review.csv')
    s.add_argument('--per-band', type=int, default=150)
    s.set_defaults(func=sample)
    v = sub.add_parser('prepare')
    v.add_argument('--review', required=True)
    v.add_argument('--out', default='approved_urls.csv')
    v.set_defaults(func=prepare)
    r = sub.add_parser('score')
    r.add_argument('--predictions', required=True)
    r.add_argument('--out', default='evaluation_summary.json')
    r.set_defaults(func=score)
    args = p.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
