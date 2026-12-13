"""RC1 no-backup reproduction and comparable RC1/RC2 receiver-core scans.

Run with -I -B. See docs/rc2/baseline.md for setup and the scope of each clock.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import re
import shutil
import statistics
import sys
import tempfile
import threading
import time
import uuid
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

import win32api
import win32con
import win32file
from PIL import Image
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
COPY = ROOT / '.work/rc2/baseline'
ART = ROOT / 'docs/rc2/evidence/baseline'
RC1 = COPY / '.work/engineering/lab-after/Lab.dll'
HELPERS = COPY / 'tests/headless'
RC1_HASH = '7ad5024f1b62683d2e76474acc9fb3ee862a6d0522a494e089a19c4a49d42fd3'
RESERVE = 5 * 1024**3


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require(value, reason):
    if not value:
        raise AssertionError(reason)


sys.dont_write_bytecode = True
require(COPY.resolve() == COPY, 'Invalid copy location')
require(digest(RC1) == RC1_HASH, 'RC1 lab hash mismatch')
require(digest(HELPERS / 'lab.py') == '1078c5efad494e00c6c86780880f25ac9edd74ebf1588e0bedae8126e98c778b',
        'RC1 lab helper hash mismatch')
require(digest(HELPERS / 'sender.py') == '8ef8fae7c42bf97974b6f94bd8d0f320da2971bd3723b458cfb38d29897488a3',
        'RC1 sender helper hash mismatch')
os.environ['PASTEBOUND_LAB_EVIDENCE'] = str(ART)
sys.path.insert(0, str(HELPERS))
from lab import Receiver, dump, fixture, sha
from sender import pin


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds')


def disk():
    temp = Path(tempfile.gettempdir())
    stat = shutil.disk_usage(temp)
    require(stat.free > RESERVE, 'Insufficient free space')
    sectors, size = win32file.GetDiskFreeSpace(temp.anchor)[:2]
    return {'fileSystem': win32api.GetVolumeInformation(temp.anchor)[-1],
            'fixedLocalDrive': win32file.GetDriveType(temp.anchor) == win32con.DRIVE_FIXED,
            'allocationUnitBytes': sectors * size, 'freeBytes': stat.free, 'totalBytes': stat.total}


class ScanReceiver(Receiver):
    """Allow slow scans to report their full time. Do not modify the frozen lab."""
    def cmd(self, text):
        if text != 'recent':
            return super().cmd(text)
        with self.lock:
            child = self.proc
            timeout = threading.Timer(180, child.kill)
            timeout.start()
            try:
                child.stdin.write('recent\n')
                child.stdin.flush()
                line = child.stdout.readline()
                require(line, 'Scan lab exited without a response')
                return json.loads(line)
            finally:
                timeout.cancel()


@contextmanager
def isolated(dll, receiver_type=Receiver):
    disk()
    r = receiver_type('after')
    try:
        r.dll = dll
        r.start()
        require(r.inbox.is_dir() and not list(r.inbox.iterdir()), 'Expected empty disposable profile')
        yield r
    finally:
        r.close()


@contextmanager
def edge(r):
    # Only the Playwright child inherits this private scratch location. A restarted
    # .NET lab must still resolve the original Windows temporary directory.
    scratch = r.home / 'browser'
    scratch.mkdir()
    with ExitStack() as stack:
        with patch.dict(os.environ, TMP=str(scratch), TEMP=str(scratch), TMPDIR=str(scratch)):
            pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(headless=True, channel='msedge', args=[
            '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream',
            '--disable-background-networking', '--no-proxy-server',
            '--ignore-certificate-errors-spki-list=' + pin(r)])
        stack.callback(browser.close)
        context = browser.new_context(permissions=['camera'], reduced_motion='reduce',
                                      viewport={'width': 375, 'height': 812}, accept_downloads=False)
        stack.callback(context.close)
        context.route('**/*', lambda route: route.continue_()
                      if route.request.url.startswith(r.origin + '/') else route.abort('blockedbyclient'))
        page = context.new_page()
        page.set_default_timeout(12000)
        yield browser.version, context, page


def capture_recovery(out):
    with isolated(RC1) as r, edge(r) as (version, context, page):
        out.update(browser='Headless Edge ' + version, simulatedCamera=True,
                   viewport=[375, 812], reducedMotion=True, attempts=[])
        shutter = page.locator('#shutter')

        def mode(value):
            expect(shutter).to_have_attribute('data-mode', value, timeout=12000)
            expect(shutter).to_be_enabled()

        def shot():
            # Return a freshly hashed byte identity, never a backup of the draft.
            return page.evaluate("""async () => {
              const d = await read('draft');
              if (!d) return null;
              const h = await crypto.subtle.digest('SHA-256', d.bytes);
              return {id: d.id, bytes: d.bytes.byteLength, sha256: hex(h), storedDigest: d.sha256};
            }""")

        page.goto(r.origin + '/#pair=' + r.cmd('pair')['invite'])
        page.locator('#pair').click()
        mode('capture')
        page.evaluate('navigator.serviceWorker.ready.then(() => true)')
        shutter.click()
        mode('send')
        draft = shot()
        require(draft and draft['sha256'] == draft['storedDigest'], 'Draft hash mismatch')
        out['draft'] = draft
        url = r.origin + '/api/photos/' + draft['id']

        def drop_ack(route):
            req = route.request
            require(req.method == 'POST' and req.url == url, 'Unexpected commit destination')
            # Forward the real upload once. Do not retain the body or its full reply.
            reply = r.session.post(url, headers={
                k: v for k, v in req.headers.items() if k.startswith('x-') or k == 'content-type'
            }, data=req.post_data_buffer, cookies={c['name']: c['value'] for c in context.cookies()},
                                   timeout=12, allow_redirects=False)
            out['commitHttp'] = reply.status_code
            receipt = reply.json()
            require(reply.status_code == 200 and receipt['status'] == 'received'
                    and all(receipt[k] == draft[k] for k in ('id', 'bytes', 'sha256')), 'Commit failed')
            route.abort('failed')

        page.route(url, drop_ack, times=1)
        shutter.click()
        mode('retry')
        item, = r.items()
        original = r.path(item)
        marker = original.with_name('notified')
        require(item['id'] == draft['id'] and digest(original) == draft['sha256']
                and shot() == draft and r.cmd('alerts') == [item['key']] and marker.is_file(),
                'Lost acknowledgement did not retain the committed shot')
        out['draftAfterLostReply'] = shot()
        out['initialAlertClaims'] = 1
        marker_stat = marker.stat()
        # No saved original, no restoration. Corrupt a single byte in place.
        with original.open('r+b') as f:
            f.seek(-1, os.SEEK_END)
            altered = f.read(1)[0] ^ 1
            f.seek(-1, os.SEEK_END)
            f.write(bytes([altered]))
            f.flush()
            os.fsync(f.fileno())
        damaged = digest(original)
        require(original.stat().st_size == draft['bytes'] and damaged != draft['sha256'],
                'Failed to prepare the same-size damaged file')
        out['damagedSha256'] = damaged
        for phase in ('after corruption', 'after reload', 'after receiver restart'):
            if phase == 'after reload':
                page.reload(wait_until='domcontentloaded')
                mode('send')
            if phase == 'after receiver restart':
                r.restart()
                require(r.cmd('alerts') == [], 'Alert reissued at startup')
            require(shot() == draft, 'Draft changed before retry')
            with page.expect_response(lambda resp: resp.url == url) as res:
                shutter.click()
            mode('retry')
            response = res.value
            actions = page.locator('button:visible, a:visible, [role=button]:visible').evaluate_all(
                "nodes => nodes.map(n => n.getAttribute('aria-label') || n.innerText.trim())")
            status = page.locator('#status').inner_text()
            current = shot()
            row = {'phase': phase, 'http': response.status, 'draft': current,
                   'actions': actions, 'status': status, 'pcSha256': digest(original),
                   'receiptCount': len(r.items()), 'alertClaimsInProcess': len(r.cmd('alerts')),
                   'durableAlertMarkers': len(list(r.inbox.glob('*/notified'))),
                   'remainingStages': len(list(r.incoming.iterdir()))}
            out['attempts'].append(row)
            require(response.status == 409 and current == draft and 'damaged' in status
                    and r.items() == [item] and row['pcSha256'] == damaged
                    and row['durableAlertMarkers'] == 1 and marker.stat().st_ino == marker_stat.st_ino
                    and row['alertClaimsInProcess'] == (0 if phase == 'after receiver restart' else 1)
                    and row['remainingStages'] == 0 and actions == ['Retake', 'Retry send'],
                    'Observed behaviour differed from the RC1 no-backup reproduction')
        out.update(rc1DefectReproduced=True, recoveryWithoutBackup='Failed',
                   exactDraftSurvived='Passed', duplicateAlertSuppressed='Passed')


def transfer_id(n):
    return uuid.UUID(int=n + 1)


def metadata(r, count):
    # The timestamp is deliberately independent of key order. 7879 is coprime
    # to both 1000 and 5000, so all timestamps are distinct permutations.
    image = fixture(320, 240, 'JPEG')
    common = {'fileName': 'Generated.jpg', 'format': 'jpg', 'sender': 'Synthetic',
              'width': 320, 'height': 240, 'bytes': len(image), 'sha256': sha(image)}
    start = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
    expected = [''] * count
    fingerprint = hashlib.sha256()
    for n in range(count):
        ident = transfer_id(n)
        key = 'a' * 32 + '-' + ident.hex
        offset = (7879 * n) % count
        expected[count - 1 - offset] = key
        stamp = start + dt.timedelta(seconds=offset)
        data = json.dumps(dict(common, key=key, id=str(ident), received=stamp.isoformat()),
                          separators=(',', ':')).encode()
        fingerprint.update(data)
        folder = r.inbox / key
        folder.mkdir()
        (folder / 'receipt.json').write_bytes(data)
    return expected, {'metadataStreamSha256': fingerprint.hexdigest(), 'directories': count}


def exclusive(stack, path):
    handle = win32file.CreateFile(str(path), win32con.GENERIC_READ, 0, None,
                                  win32con.OPEN_EXISTING, win32con.FILE_ATTRIBUTE_NORMAL, None)
    stack.callback(handle.Close)


def mixed(r, stack):
    r.pair()
    fingerprint = hashlib.sha256()
    for n in range(32):
        photo = fixture(320, 240, 'JPEG' if n % 2 else 'PNG', seed=n + 987,
                        orientation=6 if n % 7 == 0 else None, alpha=(n % 4 == 0))
        fingerprint.update(photo)
        r.send(photo, str(transfer_id(n)), name='Generated.jpg' if n % 2 else 'Generated.png')
    rows = sorted(r.items(), key=lambda item: item['id'])
    require(len(rows) == 32 and len(r.cmd('alerts')) == 32, 'Mixed set incomplete')
    require(len({item['received'] for item in rows}) == 32, 'Non-unique mixed timestamps')
    paths = [r.path(item) for item in rows]
    records = [p.with_name('receipt.json') for p in paths]
    thumbs = [p.with_name('thumbnail.png') for p in paths]
    for item, photo, preview in zip(rows, paths, thumbs):
        require(digest(photo) == item['sha256'], 'Original missing during fixture setup')
        with Image.open(preview) as thumbnail:
            thumbnail.load()
            require(thumbnail.format == 'PNG' and max(thumbnail.size) == 240, 'Bad generated thumbnail')
    records[0].unlink()
    records[1].write_bytes(b'{"id":')
    records[2].write_text(json.dumps(dict(rows[2], width=0)), encoding='utf8')
    exclusive(stack, records[3])
    thumbs[4].unlink()
    thumbs[5].write_bytes(b'bad png')
    exclusive(stack, thumbs[6])
    paths[7].unlink()
    paths[8].write_bytes(b'truncated')
    exclusive(stack, paths[9])
    expected = [item['key'] for item in sorted(rows[4:], key=lambda row: row['received'], reverse=True)]
    return expected, {'directories': 32, 'inputStreamSha256': fingerprint.hexdigest(),
                      'decodedThumbnailsBeforeDamage': 32, 'completeUnaffected': 22,
                      'receiptFaults': ['missing', 'malformed JSON', 'invalid width', 'exclusive lock'],
                      'thumbnailFaults': ['missing', 'corrupt', 'exclusive lock'],
                      'originalFaults': ['missing', 'truncated', 'exclusive lock']}


def scans(out, dll, save):
    out.update(timing='Lab Stopwatch around Inbox.Recent only, milliseconds',
               freshReceiverPerCase=True, measuredScansPerCase=5,
               forcedGC=False, diskCacheFlushed=False, cases=[])
    for size in (0, 1, 1000, 5000, 'mixed'):
        case = {'fixture': size, 'startUtc': utc(), 'disk': disk(), 'samples': []}
        out['cases'].append(case)
        with isolated(dll, ScanReceiver) as r, ExitStack() as stack:
            start = time.perf_counter()
            expected, info = mixed(r, stack) if size == 'mixed' else metadata(r, size)
            case.update(info, fixtureMs=round((time.perf_counter() - start) * 1000, 3),
                        expectedCount=len(expected))
            for index in range(5):
                reply = r.cmd('recent')
                require('ms' in reply and 'keys' in reply, 'Lab failed to scan')
                row = {'run': index + 1, 'ms': reply['ms'], 'count': reply['count'],
                       'orderAndMembershipMatch': reply['keys'] == expected}
                case['samples'].append(row)
                require(row['count'] == len(expected) and row['orderAndMembershipMatch'],
                        'Unexpected receipt membership or order')
            first, *rest = [s['ms'] for s in case['samples']]
            case.update(firstMs=first, repeatMedianMs=round(statistics.median(rest), 5),
                        repeatMinMs=min(rest), repeatMaxMs=max(rest), completedUtc=utc())
            if size == 'mixed':
                stack.close()
                # Releasing the lock makes exactly one additional receipt readable.
                after = r.cmd('recent')
                case['countAfterUnlock'] = after['count']
                require(after['count'] == 29, 'Receipt did not recover after unlock')
        save()
        print(size, first, rest, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rc2-lab', type=Path, help='Built candidate Lab.dll for scans only')
    parser.add_argument('--only', choices=('scans', 'recovery'))
    parser.add_argument('--label', type=str, help='Additional trial name, e.g. repeat1')
    args = parser.parse_args()
    dll = args.rc2_lab.resolve(strict=True) if args.rc2_lab else RC1
    if args.rc2_lab:
        require(args.only != 'recovery', 'Reproduction is RC1 only')
        require(dll.name == 'Lab.dll' and dll.is_relative_to(ROOT / '.work')
                and digest(dll) != RC1_HASH, 'Expected a separately built candidate Lab.dll')
    build = 'rc2' if args.rc2_lab else 'rc1'
    require(not args.label or re.fullmatch('[a-zA-Z0-9_-]{1,32}', args.label), 'Invalid label')
    tasks = [args.only] if args.only else (['scans'] if args.rc2_lab else ['recovery', 'scans'])
    for task in tasks:
        name = '-'.join(part for part in (build, task, args.label) if part)
        require(not (ART / (name + '.json')).exists(), 'Evidence exists. Use --label for a new run.')
        out = {'build': build, 'labSha256': digest(dll), 'scriptSha256': digest(Path(__file__)),
               'startUtc': utc(), 'python': platform.python_version(), 'windows': platform.version(),
               'logicalProcessors': os.cpu_count(), 'disk': disk(), 'complete': False}
        start = time.monotonic()

        def save():
            out['elapsedSeconds'] = round(time.monotonic() - start, 3)
            dump(name, out)

        save()
        try:
            if task == 'recovery':
                capture_recovery(out)
            else:
                scans(out, dll, save)
            require(digest(dll) == out['labSha256'], 'Lab binary changed during measurement')
            out['complete'] = True
        finally:
            out['endUtc'] = utc()
            save()
        print(name, 'complete', flush=True)


if __name__ == '__main__':
    main()
