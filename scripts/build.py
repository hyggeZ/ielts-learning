import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return (ROOT / name).read_text(encoding='utf-8')


def render(template, values):
    html = read(template)
    for marker, source in values.items():
        html = html.replace(f'/*{marker}*/', source)
    return html


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--server-vocabulary', action='store_true')
    parser.add_argument('--output-dir', type=Path, default=ROOT)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if args.server_vocabulary and output == ROOT:
        parser.error('Use a separate --output-dir for the server vocabulary build.')
    output.mkdir(parents=True, exist_ok=True)

    store = read('vocab-store.js')
    cloud_config = read('cloud-config.js')
    word_style = read('words.css')
    if args.server_vocabulary:
        store = 'window.IeltsServerVocabulary=true;\n' + store
        cloud_config = 'window.IeltsCloudConfig=Object.freeze({});'
        word_style += '\n#word-cloud-toggle{display:none}\n'
    shared = {
        'VOCAB_STORE': store,
        'CLOUD_CONFIG': cloud_config,
        'VOCAB_CLOUD': read('vocab-cloud.js'),
        'CLOUD_AUTH': read('cloud-auth.js'),
    }
    essays = json.loads(read('content/essays.json'))
    essay_html = render('index.template.html', {
        'STYLE': read('style.css'),
        'ESSAYS': json.dumps(essays, ensure_ascii=False).replace('</', '<\\/'),
        'IMPORT': read('text-import.js'),
        **shared,
        'ESSAY_VOCAB': read('essay-vocab.js'),
        'APP': read('app.js'),
    })
    zip_source = '/*! fflate 0.8.2\n' + read('node_modules/fflate/LICENSE') + '\n*/\n'
    word_sources = {
        'WORD_STYLE': word_style,
        **shared,
        'VOCAB_IMPORT': read('vocab-import.js'),
        'VOCAB_DECK': read('vocab-deck.js'),
        'WORD_APP': read('words.js'),
        'XLSX_ZIP': zip_source + read('node_modules/fflate/umd/index.js'),
    }
    word_html = render('words.template.html', {
        marker: source.replace('</script', '<\\/script') for marker, source in word_sources.items()
    })
    if args.server_vocabulary:
        word_html = word_html.replace('词库保存在当前浏览器。', '词库保存在服务器。')

    for name, html in [('index.html', essay_html), ('words.html', word_html)]:
        (output / name).write_bytes(html.encode('utf-8'))
        print(f'Built {name}: {len(html.encode("utf-8"))} bytes')


if __name__ == '__main__':
    main()
