import json
from pathlib import Path
from pypdf import PdfReader


def test_practical_guide_is_packaged_and_results_reconcile():
    root=Path(__file__).resolve().parents[1]/'frontend/public/documents'
    reader=PdfReader(root/'vizflow-opssim-practical-guide.pdf')
    assert len(reader.pages)==18
    manifest=json.loads((root/'practical-guide/manifest.json').read_text())
    assert len(manifest['chapters'])==manifest['pages']==18
    assert all((root/f'practical-guide/page-{i}.png').is_file() for i in range(1,19))
    text='\n'.join(page.extract_text() for page in reader.pages)
    for phrase in ['35,040','CC BY 4.0','55,576.0','23.9%','not causal','No imputation','2018-06-30']:
        assert phrase in text
    assert 'TimesFM' not in text and 'Prophet' not in text
    assert sum(bool(list(page.images)) for page in reader.pages)>=7
    result=json.loads((root/'practical-guide/results.json').read_text())
    for case in result['cases']:
        for key,total in case['totals'].items():
            assert abs(total-sum(r[key]['median'] for r in case['values']))<1e-6
    assert len(result['validation']['actual'])==30
    assert result['validation']['x_ids']==[]
