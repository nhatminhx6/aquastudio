"""Learn purpose.json again from the hand labels plus the labels corrected in the app.

    python3.12 -m venv /tmp/ml && /tmp/ml/bin/pip install scikit-learn
    /tmp/ml/bin/python -m aquaintel.classification.train            # measure and save
    /tmp/ml/bin/python -m aquaintel.classification.train --check    # measure only
"""
import argparse
import json
import re
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

from .. import ui
from ..prices import fold
from . import kind_of
from .purpose import MODEL_PATH, clean, features, vector

HAND = Path(__file__).with_name('purpose_labels.json')
# Posters dodge plain words such as "bán" and "mua", so the groups hold too few of them to learn from.
PLAIN = {
    'offer': ('Bán hồ 60x40x40 giá 500k', 'Cần bán cặp phượng hoàng', 'Bán đàn neon 100k 20 con', 'Thanh lý đèn 200k', 'Pass lại lọc thùng', 'Bán fila size 10',
              'Ai cần mua fila thì ib em', 'Shop có bán cá dĩa, ai mua liên hệ', 'Cần thanh lý bể cá', 'Cho tặng cá bảy màu ai cần qua lấy', 'Congo 100k/con', 'Bán cá',
              'Ai mua hồ cũ không', 'Có ai lấy đàn cá này không', 'Cần tìm người mua lại đèn', 'Tìm người nuôi lại bé cá'),
    'want': ('Cần mua fila', 'Cần mua hồ 1m2 cũ', 'Tìm mua cặp phượng hoàng', 'Muốn mua đèn cho hồ 60', 'Em cần mua lọc thùng giá rẻ', 'Mình muốn mua cá dĩa', 'Tìm mua dàn hồ 2 tầng', 'Cần mua cá',
             'Ai bán fila không', 'Có ai bán lọc thùng không ạ', 'Cần tìm tambra', 'Thu mua hồ cá cũ', 'Ai có neon để lại cho em', 'Cần mua 10 con tambra size 8'),
    'question': ('Cá bị bệnh gì vậy ạ', 'Cho em hỏi cá này là cá gì', 'Nước hồ bị đục phải làm sao', 'Nuôi cá dĩa cần nhiệt độ bao nhiêu', 'Hồ 60 nuôi được bao nhiêu con neon', 'Cá bỏ ăn mấy ngày rồi phải làm sao ạ',
                 'Mới mua cá về bị nấm trắng chữa sao ạ', 'Nên mua đèn nào cho hồ 60 ạ', 'Có nên thay nước mỗi ngày không', 'Mua cá ở chỗ nào uy tín ạ',
                 'Cho mình hỏi cần mua đèn gì cho hồ 60', 'Em mới chơi thì cần mua những gì ạ', 'Cho hỏi muốn mua lọc thì chọn loại nào'),
    'talk': ('Khoe hồ mới của em', 'Chúc cả nhà cuối tuần vui vẻ', 'Cá nhà em lên màu đẹp quá', 'Ngồi ngắm cá cả buổi tối', 'Hôm nay cá đẻ rồi vui quá', 'Cảm ơn anh em đã giúp đỡ', 'Đẹp', 'Đẹp quá', 'Chào cả nhà'),
}
NAMES = {'S': 'offer', 'B': 'want', 'Q': 'question', 'C': 'talk', 'U': 'unsure'}


def corrected(path):
    """{post id: kind} from labels saved by hand in the app."""
    if not path.is_file():
        return {}
    with closing(sqlite3.connect(f'file:{path}?mode=ro', uri=True)) as db:
        found = db.execute("SELECT post_id,payload FROM labels WHERE method='manual'").fetchall()
    return {pid: kind_of(json.loads(payload)['intents']) for pid, payload in found}


def examples(base):
    ui.BASE = base/'ui'
    labels = {k: NAMES[v] for k, v in json.loads(HAND.read_text()).items()} | corrected(base/'classification.sqlite')
    seen = {}
    for row in ui.aggregate_rows():
        text = clean(row.get('text'))
        if str(row['id']) in labels and text:
            seen[text] = row.get('text'), row.get('source') or '', labels[str(row['id'])]
    return [e for e in seen.values() if e[2] != 'unsure']


def families(texts):
    """Reposts and near copies share a number, so a copy never sits on both sides of a test."""
    parts = []
    for text in texts:
        flat = re.sub(r'\W+', '', fold(clean(text)))
        parts.append({flat[i:i+5] for i in range(max(1, len(flat)-4))})
    where, owner = {}, list(range(len(texts)))
    for i, part in enumerate(parts):
        shared = Counter(j for gram in part for j in where.get(gram, ()))
        for j, n in shared.items():
            if n/(len(part)+len(parts[j])-n) > .5:
                old = owner[i]
                owner = [owner[j] if o == old else o for o in owner]
        for gram in part:
            where.setdefault(gram, []).append(i)
    return owner


def fit(rows, labels):
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression
    rows = [*rows, *((text, '') for texts in PLAIN.values() for text in texts)]
    labels = [*labels, *(kind for kind, texts in PLAIN.items() for _ in texts)]
    counts = Counter(f for text, source in rows for f in features(text, source)[0])
    known = {f for f, n in counts.items() if n > 1}
    shape = DictVectorizer()
    data = shape.fit_transform([vector(*row, known) for row in rows])
    learned = LogisticRegression(alpha=1/8, class_weight='balanced', max_iter=600).fit(data, labels)
    return known, shape, learned


def export(known, shape, learned):
    weights = {name: [round(float(w), 3) for w in column] for name, column in zip(shape.get_feature_names_out(), learned.coef_.T)}
    kept = {k: v for k, v in weights.items() if max(map(abs, v)) >= .03}
    # The rest still counts towards the length of a post.
    return dict(labels=[str(c) for c in learned.classes_], bias=[round(float(b), 3) for b in learned.intercept_],
                weights=kept, vocabulary='\n'.join(sorted(known-set(kept))))


def measure(rows, labels):
    from sklearn.model_selection import StratifiedGroupKFold
    from . import purpose
    group, result = families([text for text, _ in rows]), []
    for train, test in StratifiedGroupKFold(5, shuffle=True, random_state=3).split(rows, labels, group):
        fresh = export(*fit([rows[i] for i in train], [labels[i] for i in train]))
        data = fresh['labels'], fresh['bias'], fresh['weights'], set(fresh['vocabulary'].split('\n')) | set(fresh['weights'])
        purpose.model, kept = (lambda data=data: data), purpose.model
        result += [(labels[i], *purpose.read.__wrapped__(*rows[i])) for i in test]
        purpose.model = kept
    trade = {'offer', 'want'}
    placed = [(want, got) for want, got, _ in result if got != 'unsure']
    print(f'{len(result)} bài, xếp được {len(placed)/len(result):.1%}. Trong số đó tách đúng tin rao/tìm mua với hỏi/chuyện trò '
          f'{sum((a in trade) == (b in trade) for a, b in placed)/len(placed):.1%}, đúng cả nhóm {sum(a == b for a, b in placed)/len(placed):.1%}')
    for name in ('offer', 'want', 'question', 'talk'):
        right = sum(a == b == name for a, b in placed)
        print(f'  {name}: đọc ra là đúng {right/max(1, sum(b == name for _, b in placed)):.0%}, tìm được {right/max(1, sum(a == name for a, _, _ in result)):.0%} của {sum(a == name for a, _, _ in result)}')


if __name__ == '__main__':
    options = argparse.ArgumentParser()
    options.add_argument('--data', type=Path, default=ui.BASE.parent)
    options.add_argument('--check', action='store_true')
    options = options.parse_args()
    found = examples(options.data)
    rows, labels = [e[:2] for e in found], [e[2] for e in found]
    print(Counter(labels))
    measure(rows, labels)
    if not options.check:
        MODEL_PATH.write_text(json.dumps(export(*fit(rows, labels)), ensure_ascii=False, separators=(',', ':')))
        print('Đã ghi', MODEL_PATH.name, f'{MODEL_PATH.stat().st_size/1024:.0f} KB')
