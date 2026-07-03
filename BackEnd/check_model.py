import joblib, os

m = joblib.load(os.path.join('model_for_NB', 'model.pickle'))
print('Log priors:')
for c, p in zip(m.classes_, m.class_log_prior_):
    print(f'  cls{c}: {p:.3f}')

print(f'Feature count: {m.feature_count_.shape}')

from data_setting import vocabulary_dir_path
from helper import helper
vocab = {}
idx = 0
for line in helper.read_file(vocabulary_dir_path):
    w = line.strip()
    if w:
        vocab[w] = idx
        idx += 1
print(f'Vocab size: {len(vocab)}')
for w in ['英文名称', '英文', '英语', '翻译', '名称', '英文名']:
    print(f'  {w}: {w in vocab}')
