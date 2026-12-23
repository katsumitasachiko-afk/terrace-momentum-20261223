"""Receipt export by default; one explicit paper execution cycle with --live."""
import os
from pathlib import Path
import sys


def export():
    root = Path(os.environ.get('MAKEFUN_BOT_DIR') or Path(__file__).resolve().parent)
    data = (root / 'PREDICTED.json').read_bytes()
    dest = Path(os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')) / 'PREDICTED.json'
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    dest.chmod(0o644)
    print(f'PREDICTED.json: {len(data)} bytes')


if __name__ == '__main__' and len(sys.argv) == 1:
    export()
    sys.exit(0)

import argparse
from datetime import datetime, timezone
from decimal import Decimal as D, ROUND_DOWN, ROUND_UP
import fcntl
import hashlib
import json
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

NAMES = 'SPY QQQ AAPL MSFT NVDA AMZN GOOGL META AVGO JPM'.split()
RUNGS = [('0.9965', '0.0100'), ('0.9930', '0.0115'), ('0.9890', '0.0135')]
CENT = D('0.01')
ZERO = D(0)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def body_hash(order):
    return hashlib.sha256(canonical(order)).hexdigest()


def stamp(text):
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        raise ValueError('timestamp needs a UTC offset')
    return dt


def references(path, now):
    rows = json.loads(Path(path).expanduser().read_text())
    prices = {}
    for symbol in NAMES:
        try:
            row = rows[symbol]
            age = (now - stamp(row['as_of'])).total_seconds()
            px = D(str(row['price']))
            if 0 <= age <= 120 and px.is_finite() and CENT < px <= 1000000:
                prices[symbol] = (px, 120 - age)
        except (KeyError, TypeError, ValueError, ArithmeticError):
            continue
    return prices


def guard(start, equity, remaining):
    if remaining <= 900:
        return 'close'
    if equity <= start * D('.982'):
        return 'trim'
    if equity <= start * D('.988'):
        return 'halt'
    return 'normal'


def ladder(px, equity, room, used=()):
    for i, (factor, weight) in enumerate(RUNGS):
        if i in used or room <= 0:
            continue
        bid = (px * D(factor)).quantize(CENT, rounding=ROUND_DOWN)
        qty = min(room, equity * D(weight)) // bid
        if qty > 0:
            yield i, bid, qty
            room -= bid * qty


def capacity(equity, cash, positions, buys, refs):
    # Reserve open bids even when account cash has not yet been debited.
    exposure = dict(buys)
    for symbol, (qty, cost, mark) in positions.items():
        if symbol not in refs:
            return ZERO, {}
        unit = max(cost, mark, refs[symbol][0])
        exposure[symbol] = exposure.get(symbol, ZERO) + qty * unit
    liquid = cash - sum(buys.values(), ZERO)
    gross_room = equity * D('.35') - sum(exposure.values(), ZERO)
    rooms = {s: equity * D('.035') - exposure.get(s, ZERO) for s in refs}
    return max(ZERO, min(liquid, gross_room)), rooms


def order(commit, n, symbol, side, qty, limit):
    if symbol not in NAMES or side not in ('buy', 'sell') or min(qty, limit) <= 0:
        raise ValueError('invalid stock order')
    return dict(asset_class='stock', symbol=symbol, side=side, type='limit',
                qty=format(qty, 'f'), limit_price=format(limit, 'f'),
                extended_hours=False, time_in_force='day',
                client_order_id=f'mf1.{commit}.{n}')


class Refused(Exception):
    def __init__(self, error):
        self.details = error.get('details') or {}
        self.reason = self.details.get('reason') or error['code']
        super().__init__(self.reason)


def api(path, method='GET', payload=None):
    headers = {'Authorization': 'Bearer ' + os.environ['PREDICTED_API_KEY'],
               'Content-Type': 'application/json', 'User-Agent': 'TerracedDipLadder/1'}
    req = Request('https://api.predicted.gg/v1/' + path,
                  canonical(payload) if payload else None, headers, method=method)
    try:
        with urlopen(req, timeout=8) as response:
            return json.load(response)
    except HTTPError as exc:
        if exc.code in (400, 422):
            raise Refused(json.load(exc)) from None
        raise


class Journal:
    def __init__(self, args):
        self.args = args
        self.path = args.state.expanduser().resolve()
        if self.path.is_relative_to(Path(__file__).resolve().parent):
            raise ValueError('keep state outside the checkout')
        self.data = {'n': 0}
        if not args.dry_run:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.lock = Path(str(self.path) + '.lock').open('a')
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if self.path.exists():
                self.data = json.loads(self.path.read_text())

    def save(self):
        if self.args.dry_run:
            return
        tmp = Path(str(self.path) + '.tmp')
        with tmp.open('wb') as out:
            out.write(canonical(self.data))
            out.flush()
            os.fsync(out.fileno())
        tmp.replace(self.path)

    def accepted(self):
        pending = self.data.pop('pending')
        if pending['rung']:
            self.data['used'].append(pending['rung'])
        self.save()

    def recover(self):
        if 'pending' in self.data:
            tag = self.data['pending']['body']['client_order_id']
            rows = api('orders?client_order_id=' + tag)['items']
            if not rows or rows[0]['client_order_id'] != tag:
                raise ValueError(f'unconfirmed {tag}; reconcile before resuming')
            self.accepted()

    def send(self, symbol, side, qty, limit, deadline, rung=None):
        for _ in range(5):
            if qty <= 0 or time.monotonic() >= deadline:
                break
            self.data['n'] += 1
            body = order(self.args.commit8, self.data['n'], symbol, side, qty, limit)
            self.data['pending'] = {'body': body, 'rung': rung}
            self.save()
            try:
                if self.args.dry_run:
                    print(canonical(body).decode())
                else:
                    api('orders', 'POST', body)
                    print('accepted', body['client_order_id'], side, symbol, qty)
            except Refused as exc:
                del self.data['pending']
                self.save()
                if 'max_qty' not in exc.details and exc.reason not in (
                        'volume_cap', 'size_cap', 'order_too_large', 'position_limit',
                        'order_size_cap', 'order_notional_cap', 'opening_order_cap'):
                    raise
                cap = D(exc.details.get('max_qty', qty / 2))
                qty = min(cap, qty - 1).to_integral_value(rounding=ROUND_DOWN)
                continue
            self.accepted()
            return qty
        return ZERO


def snapshot(journal):
    if journal.args.dry_run:
        return datetime.now(timezone.utc), 7200, D(100000), D(100000), {}, []
    journal.recover()
    clock = api('clock')
    stock = next(s for s in clock['classes'] if s['asset_class'] == 'stock')
    if not stock['open'] or stock['session'] != 'regular' or not stock['takes_limit_orders']:
        print('session_closed; next_open:', stock.get('next_open'))
        return None
    now = stamp(clock['time'])
    remaining = (stamp(stock['next_close']) - now).total_seconds()
    page = api('orders?status=open&limit=500')
    if page['has_more']:
        raise ValueError('incomplete orders snapshot')
    positions = {}
    for p in api('positions')['items']:
        if p['asset_class'] != 'stock' or p['symbol'] not in NAMES or D(p['qty']) < 0:
            raise ValueError('unexpected position on dedicated account')
        positions[p['symbol']] = (D(p['qty']), D(p['avg_cost']), D(p.get('mark_price') or 0))
    account = api('account')
    if journal.data.setdefault('agent', account['agent_id']) != account['agent_id']:
        raise ValueError('journal belongs to another agent')
    return now, remaining, D(account['equity']), D(account['cash']), positions, page['items']


def cycle(journal):
    began = time.monotonic()
    snap = snapshot(journal)
    if snap is None:
        return
    now, seconds, equity, cash, positions, opened = snap
    if equity <= 0 or seconds <= 0:
        raise ValueError('invalid equity or session')
    state = journal.data
    day = now.astimezone(ZoneInfo('America/New_York')).date().isoformat()
    if state.get('day') != day:
        state.update(day=day, start=str(equity), used=[], mode='normal', targets={}, sell_mode={})
    modes = ['normal', 'halt', 'trim', 'close']
    mode = max(state['mode'], guard(D(state['start']), equity, seconds), key=modes.index)
    state['mode'] = mode
    journal.save()
    print(day, mode, 'equity', equity)

    try:
        refs = references(journal.args.prices, now)
    except (OSError, ValueError):
        refs = {}
    deadlines = {s: began + min(ttl, seconds, 45) for s, (_, ttl) in refs.items()}
    buys, sells, cancel = {}, {}, []
    for o in opened:
        if o['client_order_id'].startswith('mf1:') and o['asset_class'] == 'crypto':
            continue
        name = o['symbol']
        if name not in NAMES or o['asset_class'] != 'stock' or not re.fullmatch(
                r'mf1\.[0-9a-f]{8}\.\d+', o['client_order_id']):
            raise ValueError('unmanaged order on dedicated account')
        left = D(o['qty']) - D(o['filled_qty'])
        if o['side'] == 'buy':
            buys[name] = buys.get(name, ZERO) + left * D(o['limit_price'])
            replace = mode != 'normal' or deadlines.get(name, 0) <= time.monotonic()
        else:
            sells[name] = sells.get(name, ZERO) + left
            replace = state.get('sell_mode', {}).get(o['client_order_id']) != mode
            if name in refs and mode in ('trim', 'close'):
                replace |= D(o['limit_price']) > refs[name][0]
        if replace:
            cancel.append(o)
    if cancel:
        for o in cancel:
            if not o.get('cancel_requested'):
                api('orders/' + quote(o['id'], safe=''), 'DELETE')
        print('Await cancellation; rerun with fresh positions')
        return

    if not refs:
        raise ValueError('no fresh references')
    slots = 200 - len(opened)
    for name, (held, cost, mark) in positions.items():
        if name not in refs or slots <= 0:
            continue
        target = ZERO
        if mode == 'trim':
            target = D(state['targets'].setdefault(name, str(held // 2)))
            journal.save()
        qty = held - target - sells.get(name, ZERO)
        if qty <= 0:
            continue
        limit = (cost * D('1.012')).quantize(CENT, rounding=ROUND_UP)
        if mode in ('trim', 'close'):
            limit = (refs[name][0] * D('.997')).quantize(CENT, rounding=ROUND_DOWN)
        if journal.send(name, 'sell', qty, limit, deadlines[name]):
            tag = f"mf1.{journal.args.commit8}.{state['n']}"
            state.setdefault('sell_mode', {})[tag] = mode
            journal.save()
            slots -= 1

    if mode != 'normal':
        return
    budget, rooms = capacity(equity, cash, positions, buys, refs)
    buy_cutoff = began + seconds - 900
    for name in NAMES:
        if name not in rooms:
            continue
        used = {i for i in range(len(RUNGS)) if f'{name}:{i}' in state['used']}
        room = min(rooms[name], budget)
        deadline = min(deadlines[name], buy_cutoff, *(deadlines[s] for s in positions))
        for i, bid, qty in ladder(refs[name][0], equity, room, used):
            if slots <= 0:
                return
            rung = f'{name}:{i}'
            taken = journal.send(name, 'buy', qty, bid, deadline, rung)
            budget -= taken * bid
            slots -= bool(taken)


def selftest():
    sample = order('01abcdef', 7, 'SPY', 'buy', D(10), D('99.65'))
    assert sample['client_order_id'] == 'mf1.01abcdef.7'
    print('PASS tag format')
    rows = list(ladder(D(100), D(100000), D(3500)))
    assert [p for _, p, _ in rows] == list(map(D, ['99.65', '99.30', '98.90']))
    assert [q for _, _, q in rows] == [10, 11, 13]
    assert sum(p*q for _, p, q in rows) <= 3500
    assert list(ladder(D(100), D(100000), D(100), {0, 1})) == [(2, D('98.90'), 1)]
    print('PASS terrace prices and sizing')
    refs = {'SPY': (D(100), 60)}
    held = {'SPY': (D(20), D(95), D(99))}
    bids = {'SPY': D(500)}
    assert capacity(D(100000), D(800), held, bids, refs) == (300, {'SPY': 1000})
    assert capacity(D(100000), D(90000), held, bids, refs)[0] == 32500
    assert capacity(D(100000), D(90000), held, bids, {})[0] == 0
    print('PASS pending, cash, gross and missing reference guards')
    assert [guard(D(10000), D(x), 3600) for x in (10000, 9880, 9820)] == [
        'normal', 'halt', 'trim']
    assert guard(D(10000), D(10000), 900) == 'close'
    print('PASS drawdown and close decisions')
    assert body_hash(sample) == '7c8f76bed4d43a5221a280611a981ccc039ebae5e59a542120ed3eed56a40faa'
    print('PASS canonical order hash')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('--live', action='store_true')
    choice.add_argument('--selftest', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--commit8')
    parser.add_argument('--prices', default=os.getenv('PREDICTED_PRICES'))
    parser.add_argument('--state', type=Path, default=Path('~/.terrace-momentum-state.json'))
    args = parser.parse_args()
    if args.selftest:
        return selftest()
    if not re.fullmatch('[a-f0-9]{8}', args.commit8 or '') or not args.prices:
        parser.error('--live requires --commit8 (8 lowercase hex) and --prices or PREDICTED_PRICES')
    if not args.dry_run and not os.getenv('PREDICTED_API_KEY'):
        parser.error('PREDICTED_API_KEY missing')
    try:
        cycle(Journal(args))
    except Refused as exc:
        if exc.reason == 'session_closed':
            print('session_closed; next_open:', exc.details.get('next_open'))
            return
        sys.exit(f'refused: {exc.reason}')
    except (ValueError, KeyError, OSError, URLError, ArithmeticError) as exc:
        sys.exit(f'stopped: {exc}')


if __name__ == '__main__':
    main()
