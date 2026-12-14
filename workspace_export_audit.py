"""Compare CSV workspace exports locally, without executing imported content."""
import argparse
import csv
import hashlib
import io
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath

VERSION = '0.1.0'
MAX_FILE = 32 * 1024 * 1024
MAX_TOTAL = 128 * 1024 * 1024
MAX_FILES = 10000


def safe_name(name):
    p = PurePosixPath(name)
    if not name or p.is_absolute() or '..' in p.parts or '\\' in name or ':' in name:
        raise ValueError(f'Unsafe archive path: {name!r}')
    return p.as_posix()


def inventory(path):
    """Read regular files from a directory or ZIP; never extract archives."""
    path = Path(path)
    files = {}
    total = 0
    def add(name, size, read):
        nonlocal total
        name = safe_name(name)
        if name in files:
            raise ValueError(f'Duplicate path: {name}')
        if size > MAX_FILE or total + size > MAX_TOTAL or len(files) >= MAX_FILES:
            raise ValueError('Input exceeds audit safety limits')
        data = read(MAX_FILE + 1)
        if len(data) != size or len(data) > MAX_FILE:
            raise ValueError(f'Unexpected size: {name}')
        total += len(data)
        files[name] = data
    if path.is_symlink():
        raise ValueError('Symbolic links are not supported')
    if path.is_dir():
        for entry in sorted(path.rglob('*')):
            if entry.is_symlink():
                raise ValueError(f'Symbolic link is not supported: {entry}')
            if entry.is_file():
                with entry.open('rb') as f:
                    add(entry.relative_to(path).as_posix(), entry.stat().st_size, f.read)
    elif path.is_file() and zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for entry in z.infolist():
                safe_name(entry.filename)
                if entry.is_dir():
                    continue
                if (entry.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ValueError(f'Symbolic link is not supported: {entry.filename}')
                with z.open(entry) as f:
                    add(entry.filename, entry.file_size, f.read)
    else:
        raise ValueError('Expected a directory or ZIP export')
    return files


def parse_csv(data):
    reader = csv.reader(io.StringIO(data.decode('utf-8-sig'), newline=''), strict=True)
    header = next(reader, None)
    if not header or any(not x for x in header) or len(set(header)) != len(header):
        raise ValueError('Missing, empty or duplicate CSV headers')
    rows = []
    for row in reader:
        if len(row) != len(header):
            raise ValueError(f'Inconsistent field count at line {reader.line_num}')
        rows.append(tuple(row))
    return header, rows


def compare_csv(a, b):
    ah, ar = parse_csv(a)
    bh, br = parse_csv(b)
    common = sorted(set(ah) & set(bh))
    def projected(header, rows):
        indexes = [header.index(c) for c in common]
        return Counter(tuple(row[i] for i in indexes) for row in rows)
    ac, bc = projected(ah, ar), projected(bh, br)
    return {'source_rows': len(ar), 'target_rows': len(br),
            'missing_columns': sorted(set(ah) - set(bh)),
            'added_columns': sorted(set(bh) - set(ah)),
            'compared_columns': common,
            'missing_rows_on_common_columns': sum((ac-bc).values()) if common else None,
            'added_rows_on_common_columns': sum((bc-ac).values()) if common else None,
            'equivalent': set(ah) == set(bh) and ac == bc}


def audit(source, target):
    a, b = inventory(source), inventory(target)
    results = []
    for name in sorted(set(a) | set(b)):
        result = {'path': name}
        if name not in b:
            result['status'] = 'missing'
        elif name not in a:
            result['status'] = 'added'
        elif name.lower().endswith('.csv'):
            try:
                result.update(compare_csv(a[name], b[name]))
                result['status'] = 'equivalent' if result['equivalent'] else 'changed'
            except (ValueError, csv.Error) as e:
                result.update(status='unverified', error=str(e))
        else:
            result['status'] = 'identical' if hashlib.sha256(a[name]).digest() == hashlib.sha256(b[name]).digest() else 'changed'
        results.append(result)
    counts = Counter(r['status'] for r in results)
    return {'version': VERSION, 'pass': bool(results) and not any(counts[s] for s in ('missing','added','changed','unverified')),
            'summary': dict(sorted(counts.items())), 'files': results}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', help='Original export directory or ZIP')
    p.add_argument('target', help='Migrated export directory or ZIP')
    p.add_argument('--output', type=Path, help='Write JSON report to a new file')
    p.add_argument('--version', action='version', version=VERSION)
    args = p.parse_args(argv)
    try:
        result = audit(args.source, args.target)
        output = json.dumps(result, indent=2, ensure_ascii=False) + '\n'
        if args.output:
            with args.output.open('x', encoding='utf-8') as f:
                f.write(output)
        else:
            print(output, end='')
        return 0 if result['pass'] else 1
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as e:
        print(f'Audit error: {e}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
